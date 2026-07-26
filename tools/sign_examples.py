#!/usr/bin/env python3
"""Sign the example authority grants and Trust Receipts.

The v0.1 package shipped integrity blocks filled with illustrative values, so
nothing downstream could tell a correct implementation from a plausible-looking
one. This signs them for real, reusing the RFC 8785 canonicalizer and the
base64url helpers from ``src/trust_receipt_reference`` rather than carrying a
second canonicalizer that could drift from the first.

Deterministic: keys come from fixed seeds, so re-running produces a
byte-identical tree and CI can assert it.

    python3 tools/sign_examples.py            # sign, rewriting examples/cases/
    python3 tools/sign_examples.py --check    # fail if any signature is stale

The keys are generated from hardcoded seeds to make the examples reproducible.
They are not secret and must never be used for anything.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.serialization import (  # noqa: E402
    Encoding,
    PublicFormat,
)

from trust_receipt_reference.jcs import canonicalize  # noqa: E402
from trust_receipt_reference.receipt import content_digest  # noqa: E402
from trust_receipt_reference.trust_store import b64u_encode  # noqa: E402

CASES_DIR = REPO_ROOT / "examples" / "cases"
TRUST_STORE = REPO_ROOT / "examples" / "trust-store.json"

INTEGRITY_KEY = "integrity"
CANONICALIZATION = "JCS (RFC 8785)"
ALGORITHM = "Ed25519"
HASH_ALGORITHM = "SHA-256"

# Which key signs which record type. Grants and receipts are signed by
# different keys because they are issued by different functions: a grant is
# issued when authority is delegated, a receipt when an action is recorded.
SIGNING_KEYS = {
    "grant": ("key-northstar-grants-2026-07", bytes(range(32))),
    "receipt": ("key-northstar-receipts-2026-07", bytes(range(32, 64))),
}

RECORD_TYPES = {
    "grant": "nhi_authority_grant",
    "receipt": "trust_receipt_nhi_extension",
}


def classify(record: dict) -> str | None:
    """Record kind from its own identifier field, matching tools/lib/schemas.mjs."""
    if "grant_id" in record:
        return "grant"
    if "receipt_id" in record:
        return "receipt"
    if "identity_id" in record:
        return "identity"
    return None


def signing_object(record: dict, kind: str, key_id: str) -> dict:
    """Build the object whose canonical form is signed.

    The digest covers the record with its own ``integrity`` block removed —
    a block cannot attest to itself. ``signature_algorithm``, ``key_id``, and
    ``record_type`` sit *inside* the signed bytes for the reason the
    issuer-authentication profile gives: an attacker who can edit unsigned
    bytes must not be able to steer the verifier's algorithm choice, point it
    at a different key, or replay a grant's proof onto a receipt.
    """
    body = {key: value for key, value in record.items() if key != INTEGRITY_KEY}
    return {
        "canonicalization_method": CANONICALIZATION,
        "content_digest": content_digest(body),
        "key_id": key_id,
        "record_type": RECORD_TYPES[kind],
        "signature_algorithm": ALGORITHM,
    }


def build_integrity(record: dict, kind: str) -> dict:
    key_id, seed = SIGNING_KEYS[kind]
    private_key = Ed25519PrivateKey.from_private_bytes(seed)

    obj = signing_object(record, kind, key_id)
    signature = b64u_encode(private_key.sign(canonicalize(obj)))

    integrity = {
        "canonicalization_method": CANONICALIZATION,
        "signature_algorithm": ALGORITHM,
        "key_id": key_id,
        "signature": signature,
    }

    if kind == "receipt":
        # The receipt schema carries the digest explicitly so a reader can see
        # what was hashed without recomputing it. The grant schema has no such
        # field, so there the digest exists only inside the signature.
        integrity["hash_algorithm"] = HASH_ALGORITHM
        integrity["record_hash"] = obj["content_digest"].split(":", 1)[1]

    return integrity


def record_files() -> list[Path]:
    return sorted(CASES_DIR.glob("*/*.json"))


def process(check_only: bool) -> int:
    if not CASES_DIR.is_dir():
        print(f"no example cases at {CASES_DIR}", file=sys.stderr)
        return 1

    stale: list[str] = []
    signed = 0

    for path in record_files():
        if path.name == "case.json":
            continue

        record = json.loads(path.read_text(encoding="utf-8"))
        kind = classify(record)
        if kind in (None, "identity"):
            # Identity records carry no integrity block in v0.1.
            continue

        integrity = build_integrity(record, kind)
        relative = path.relative_to(REPO_ROOT)

        if record.get(INTEGRITY_KEY) == integrity:
            signed += 1
            continue

        if check_only:
            stale.append(str(relative))
            continue

        record[INTEGRITY_KEY] = integrity
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        signed += 1

    if check_only and stale:
        print("stale signatures in: " + ", ".join(stale), file=sys.stderr)
        print("run: python3 tools/sign_examples.py", file=sys.stderr)
        return 1

    if not check_only:
        write_trust_store()

    verb = "verified" if check_only else "signed"
    print(f"{verb} {signed} record(s)")
    return 0


def write_trust_store() -> None:
    """Publish the public halves a verifier needs.

    Same shape as ``vectors/trust-store.json``, minus ``issuer_id``: the v0.1
    integrity block has no issuer field and is a closed schema, so keys bind by
    ``key_id`` alone. That is a weaker binding than the issuer-authentication
    profile provides, and reconciling the two integrity models is open work —
    see docs/nhig-package.md.
    """
    keys = []
    for kind, (key_id, seed) in sorted(SIGNING_KEYS.items()):
        public = Ed25519PrivateKey.from_private_bytes(seed).public_key()
        keys.append(
            {
                "algorithm": ALGORITHM.lower(),
                "key_id": key_id,
                "public_key": b64u_encode(public.public_bytes(Encoding.Raw, PublicFormat.Raw)),
                "signs": RECORD_TYPES[kind],
            }
        )

    document = {
        "description": (
            "Public keys for the example records under examples/cases/. Generated from "
            "hardcoded seeds so the examples are reproducible; not secret, and not for "
            "any other use."
        ),
        "canonicalization_method": CANONICALIZATION,
        "keys": keys,
    }
    TRUST_STORE.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify committed signatures instead of rewriting them",
    )
    args = parser.parse_args()
    return process(args.check)


if __name__ == "__main__":
    raise SystemExit(main())
