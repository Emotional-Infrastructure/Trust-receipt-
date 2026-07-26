#!/usr/bin/env python3
"""Regenerate the conformance vectors under ``vectors/``.

Deterministic: keys come from fixed seeds and timestamps are frozen, so
re-running this produces a byte-identical tree. That matters because the
vectors are the artifact a second implementation is judged against -- if they
churned on every run, nobody could tell a real regression from noise.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)

from trust_receipt_reference.issuer_auth import sign_receipt  # noqa: E402
from trust_receipt_reference.trust_store import (  # noqa: E402
    TrustStore,
    TrustedKey,
    b64u_encode,
)

VECTORS_DIR = REPO_ROOT / "vectors"

ISSUER = "https://issuer.example/trust-receipts"
OTHER_ISSUER = "https://other.example/trust-receipts"
SIGNED_AT = "2026-07-25T11:53:00Z"

PRIMARY_SEED = bytes(range(32))
SECONDARY_SEED = bytes(range(32, 64))
UNTRUSTED_SEED = bytes(range(64, 96))

primary = Ed25519PrivateKey.from_private_bytes(PRIMARY_SEED)
secondary = Ed25519PrivateKey.from_private_bytes(SECONDARY_SEED)
untrusted = Ed25519PrivateKey.from_private_bytes(UNTRUSTED_SEED)


def public_bytes(key: Ed25519PrivateKey) -> bytes:
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PublicFormat,
    )

    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def base_receipt(action: str = "model.deploy") -> dict:
    return {
        "spec_version": "0.1.1",
        "payload": {
            "action": action,
            "actor": "agent://example/planner",
            "occurred_at": "2026-07-25T11:52:41Z",
            "inputs": {"model": "example-7b", "target": "production"},
            "outcome": "applied",
        },
    }


def build_trust_store() -> TrustStore:
    return TrustStore(
        [
            TrustedKey(ISSUER, "2026-07-a3f1", "ed25519", public_bytes(primary)),
            TrustedKey(ISSUER, "2026-07-b7c2", "ed25519", public_bytes(secondary)),
            TrustedKey(OTHER_ISSUER, "2026-07-a3f1", "ed25519", public_bytes(secondary)),
            # Deliberately registered under an algorithm that does not match
            # what vector 07 asserts, to exercise the downgrade check.
            TrustedKey(ISSUER, "mislabelled", "ecdsa-p256-sha256", public_bytes(primary)),
        ]
    )


def vectors() -> list[dict]:
    out: list[dict] = []

    def add(id_, description, receipt, expect, failure_code=None):
        entry = {
            "id": id_,
            "description": description,
            "expect": expect,
            "receipt": receipt,
        }
        if failure_code:
            entry["failure_code"] = failure_code
        out.append(entry)

    signed = sign_receipt(
        base_receipt(), private_key=primary, issuer_id=ISSUER,
        key_id="2026-07-a3f1", signed_at=SIGNED_AT,
    )

    # 01
    add("01-valid", "Valid receipt, signing key present in trust store", signed, "pass")

    # 02
    minimal = sign_receipt(
        base_receipt(), private_key=primary, issuer_id=ISSUER, key_id="2026-07-a3f1",
    )
    add("02-valid-minimal", "Valid receipt with signed_at omitted", minimal, "pass")

    # 03 -- the load-bearing fail-closed vector
    unsigned = base_receipt()
    unsigned["content_digest"] = signed["content_digest"]
    add(
        "03-missing-proof",
        "No issuer_proof at all; profile must reject rather than skip",
        unsigned,
        "fail",
        "missing_issuer_proof",
    )

    # 04
    foreign = sign_receipt(
        base_receipt(), private_key=untrusted, issuer_id=ISSUER,
        key_id="not-in-store", signed_at=SIGNED_AT,
    )
    add(
        "04-unknown-key",
        "Signature is internally valid but the key is not configured",
        foreign,
        "fail",
        "unknown_key",
    )

    # 05
    tampered = json.loads(json.dumps(signed))
    tampered["payload"]["outcome"] = "rolled_back"
    add(
        "05-payload-tampered",
        "Payload mutated after signing",
        tampered,
        "fail",
        "digest_mismatch",
    )

    # 06
    corrupt = json.loads(json.dumps(signed))
    corrupt["issuer_proof"]["signature"] = corrupt["issuer_proof"]["signature"][:-6]
    add(
        "06-signature-corrupt",
        "Signature truncated",
        corrupt,
        "fail",
        "invalid_signature",
    )

    # 07
    mislabelled = sign_receipt(
        base_receipt(), private_key=primary, issuer_id=ISSUER,
        key_id="mislabelled", signed_at=SIGNED_AT,
    )
    add(
        "07-algorithm-mismatch",
        "Asserted algorithm differs from the trusted key's registered algorithm",
        mislabelled,
        "fail",
        "algorithm_mismatch",
    )

    # 08
    none_alg = json.loads(json.dumps(signed))
    none_alg["issuer_proof"]["algorithm"] = "none"
    add(
        "08-algorithm-none",
        'Unregistered algorithm "none"; must not fall through to accepting',
        none_alg,
        "fail",
        "unsupported_algorithm",
    )

    # 09
    swapped_key = json.loads(json.dumps(signed))
    swapped_key["issuer_proof"]["key_id"] = "2026-07-b7c2"
    add(
        "09-key-id-swapped",
        "key_id swapped to another trusted key of the same issuer",
        swapped_key,
        "fail",
        "invalid_signature",
    )

    # 10
    swapped_issuer = json.loads(json.dumps(signed))
    swapped_issuer["issuer_proof"]["issuer_id"] = OTHER_ISSUER
    add(
        "10-issuer-id-swapped",
        "issuer_id swapped to another configured issuer",
        swapped_issuer,
        "fail",
        "invalid_signature",
    )

    # 11
    self_certifying = sign_receipt(
        base_receipt(), private_key=untrusted, issuer_id=ISSUER,
        key_id="self-certifying", signed_at=SIGNED_AT,
    )
    self_certifying["issuer_proof"]["public_key"] = b64u_encode(public_bytes(untrusted))
    add(
        "11-embedded-public-key",
        "Receipt carries its own public key; must not be allowed to self-certify",
        self_certifying,
        "fail",
        "unknown_key",
    )

    # 12
    edge = {
        "spec_version": "0.1.1",
        "payload": {
            "zeta": 1.0,
            "alpha": 1,
            "unicode": "café ☃ \U0001f600",
            "escapes": 'quote:" backslash:\\ tab:\t newline:\n',
            "exponent": 1e21,
            "small": 1e-7,
            "negative_zero": -0.0,
            "nested": {"b": [1, 2.5, True, None], "a": {}},
        },
    }
    edge_signed = sign_receipt(
        edge, private_key=primary, issuer_id=ISSUER,
        key_id="2026-07-a3f1", signed_at=SIGNED_AT,
    )
    add(
        "12-canonicalization-edges",
        "Key ordering, unicode, escapes and number formatting must canonicalize identically",
        edge_signed,
        "pass",
    )

    # 13
    other = sign_receipt(
        base_receipt("model.rollback"), private_key=primary, issuer_id=ISSUER,
        key_id="2026-07-a3f1", signed_at=SIGNED_AT,
    )
    transplant = json.loads(json.dumps(other))
    transplant["payload"] = base_receipt()["payload"]
    add(
        "13-proof-transplant",
        "Proof lifted from a different receipt and attached to this payload",
        transplant,
        "fail",
        "digest_mismatch",
    )

    return out


def main() -> None:
    VECTORS_DIR.mkdir(exist_ok=True)
    for stale in VECTORS_DIR.glob("*.json"):
        stale.unlink()

    store = build_trust_store()
    (VECTORS_DIR / "trust-store.json").write_text(
        json.dumps(store.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    entries = vectors()
    for entry in entries:
        path = VECTORS_DIR / f"{entry['id']}.json"
        path.write_text(
            json.dumps(entry, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    manifest = {
        "profile": "trust-receipt-issuer-auth/1",
        "trust_store": "trust-store.json",
        "vectors": [
            {
                "id": e["id"],
                "description": e["description"],
                "expect": e["expect"],
                **({"failure_code": e["failure_code"]} if "failure_code" in e else {}),
            }
            for e in entries
        ],
    }
    (VECTORS_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(entries)} vectors to {VECTORS_DIR}")


if __name__ == "__main__":
    main()
