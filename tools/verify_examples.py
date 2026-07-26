#!/usr/bin/env python3
"""Verify the integrity block on every example grant and Trust Receipt.

Signing is only worth something if verification fails closed, so this is a
separate program from the signer and shares no code path with it beyond the
canonicalizer. Every failure has a distinct reason, because "rejected for the
right reason" and "rejected by accident" are different results.

    python3 tools/verify_examples.py

Records under examples/invalid/ are deliberately malformed schema fixtures and
are skipped: they exist to test schema rejection, not signatures.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from cryptography.exceptions import InvalidSignature  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PublicKey,
)

from trust_receipt_reference.jcs import canonicalize  # noqa: E402
from trust_receipt_reference.receipt import content_digest  # noqa: E402
from trust_receipt_reference.trust_store import b64u_decode  # noqa: E402

from sign_examples import (  # noqa: E402
    ALGORITHM,
    CANONICALIZATION,
    CASES_DIR,
    HASH_ALGORITHM,
    INTEGRITY_KEY,
    RECORD_TYPES,
    TRUST_STORE,
    classify,
    signing_object,
)


class VerificationFailure(Exception):
    """Raised with a stable reason code the caller reports verbatim."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}{': ' + detail if detail else ''}")
        self.code = code


def load_trust_store() -> dict[str, dict]:
    if not TRUST_STORE.exists():
        raise SystemExit(f"no trust store at {TRUST_STORE}; run tools/sign_examples.py")
    document = json.loads(TRUST_STORE.read_text(encoding="utf-8"))
    return {key["key_id"]: key for key in document["keys"]}


def verify(record: dict, kind: str, trusted: dict[str, dict]) -> None:
    integrity = record.get(INTEGRITY_KEY)
    if not isinstance(integrity, dict):
        raise VerificationFailure("missing_integrity")

    for field in ("canonicalization_method", "signature_algorithm", "key_id", "signature"):
        if not integrity.get(field):
            raise VerificationFailure("malformed_integrity", f"no {field}")

    if integrity["canonicalization_method"] != CANONICALIZATION:
        raise VerificationFailure(
            "unsupported_canonicalization", integrity["canonicalization_method"]
        )

    if integrity["signature_algorithm"] != ALGORITHM:
        raise VerificationFailure("unsupported_algorithm", integrity["signature_algorithm"])

    # Trust comes from the configured store, never from the record. A key named
    # by the record that the store does not hold is not a key.
    key = trusted.get(integrity["key_id"])
    if key is None:
        raise VerificationFailure("unknown_key", integrity["key_id"])

    if key["algorithm"] != ALGORITHM.lower():
        raise VerificationFailure("algorithm_mismatch", key["algorithm"])

    # A key registered for grants must not be accepted on a receipt.
    if key.get("signs") != RECORD_TYPES[kind]:
        raise VerificationFailure(
            "record_type_mismatch", f"{integrity['key_id']} signs {key.get('signs')}"
        )

    body = {name: value for name, value in record.items() if name != INTEGRITY_KEY}
    digest = content_digest(body)

    if kind == "receipt":
        if integrity.get("hash_algorithm") != HASH_ALGORITHM:
            raise VerificationFailure(
                "unsupported_hash_algorithm", str(integrity.get("hash_algorithm"))
            )
        if integrity.get("record_hash") != digest.split(":", 1)[1]:
            raise VerificationFailure("digest_mismatch")

    obj = signing_object(record, kind, integrity["key_id"])
    if obj["content_digest"] != digest:
        raise VerificationFailure("digest_mismatch")

    public_key = Ed25519PublicKey.from_public_bytes(b64u_decode(key["public_key"]))
    try:
        public_key.verify(b64u_decode(integrity["signature"]), canonicalize(obj))
    except (InvalidSignature, ValueError):
        raise VerificationFailure("invalid_signature") from None


def main() -> int:
    trusted = load_trust_store()
    failures = 0
    checked = 0

    print("\nExample integrity blocks")
    print("-" * 24)

    for path in sorted(CASES_DIR.glob("*/*.json")):
        if path.name == "case.json":
            continue

        record = json.loads(path.read_text(encoding="utf-8"))
        kind = classify(record)
        if kind in (None, "identity"):
            continue

        relative = path.relative_to(CASES_DIR)
        checked += 1
        try:
            verify(record, kind, trusted)
        except VerificationFailure as failure:
            failures += 1
            print(f"  FAIL  {relative}  {failure}")
        else:
            print(f"  PASS  {relative}  {kind}")

    print("")
    if failures:
        print(f"Integrity verification: {failures} of {checked} record(s) failed")
        return 1
    print(f"Integrity verification: {checked} record(s) verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
