"""Issuer authentication: signing and the normative verification procedure.

What this delivers is *attribution*, not non-repudiation. A verified receipt
shows that a key the verifier already trusted signed this digest. It does not
establish when that happened (the timestamp is issuer-asserted), nor that the
key was uncompromised at the time, nor that no sibling receipts were
suppressed. Those are separate, still-open risks; claiming the stronger word
before they close would overstate what the mechanism does.
"""

from __future__ import annotations

from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .errors import FailureCode, VerificationError
from .jcs import canonicalize
from .receipt import PAYLOAD_KEY, PROOF_KEY, content_digest
from .trust_store import (
    SUPPORTED_ALGORITHMS,
    TrustStore,
    TrustedKey,
    b64u_decode,
    b64u_encode,
)

__all__ = [
    "PROFILE_VERSION",
    "signing_object",
    "sign_receipt",
    "verify_receipt",
    "VerificationResult",
]

PROFILE_VERSION = "trust-receipt-issuer-auth/1"

_REQUIRED_PROOF_FIELDS = ("issuer_id", "key_id", "algorithm", "signature")


def signing_object(
    *,
    algorithm: str,
    content_digest_value: str,
    issuer_id: str,
    key_id: str,
    signed_at: str | None = None,
) -> dict:
    """Build the object whose canonical form is signed.

    ``algorithm`` and ``key_id`` are inside the signed bytes deliberately: an
    attacker who can edit unsigned bytes must not be able to steer the
    verifier's algorithm choice or point it at a different key.
    """
    obj = {
        "algorithm": algorithm,
        "content_digest": content_digest_value,
        "issuer_id": issuer_id,
        "key_id": key_id,
    }
    if signed_at is not None:
        obj["signed_at"] = signed_at
    return obj


def sign_receipt(
    receipt: dict,
    *,
    private_key: Ed25519PrivateKey,
    issuer_id: str,
    key_id: str,
    signed_at: str | None = None,
    algorithm: str = "ed25519",
) -> dict:
    """Return a copy of ``receipt`` carrying an ``issuer_proof``."""
    if algorithm not in SUPPORTED_ALGORITHMS:
        raise ValueError(f"unsupported algorithm: {algorithm}")

    digest = content_digest(receipt[PAYLOAD_KEY])
    to_sign = signing_object(
        algorithm=algorithm,
        content_digest_value=digest,
        issuer_id=issuer_id,
        key_id=key_id,
        signed_at=signed_at,
    )
    signature = private_key.sign(canonicalize(to_sign))

    proof = {
        "issuer_id": issuer_id,
        "key_id": key_id,
        "algorithm": algorithm,
        "signature": b64u_encode(signature),
    }
    if signed_at is not None:
        proof["signed_at"] = signed_at

    signed = dict(receipt)
    signed["content_digest"] = digest
    signed[PROOF_KEY] = proof
    return signed


class VerificationResult:
    """A successful verification. Carries the authenticated issuer identity.

    Reporting a receipt as "verified" without saying *which issuer* it was
    verified against invites the caller to read integrity as attribution, so
    the issuer is part of the result rather than an optional extra.
    """

    def __init__(self, issuer_id: str, key_id: str, algorithm: str) -> None:
        self.verified = True
        self.issuer_id = issuer_id
        self.key_id = key_id
        self.algorithm = algorithm

    def __repr__(self) -> str:  # pragma: no cover - display helper
        return (
            f"VerificationResult(issuer_id={self.issuer_id!r}, "
            f"key_id={self.key_id!r}, algorithm={self.algorithm!r})"
        )


def verify_receipt(receipt: Any, trust_store: TrustStore) -> VerificationResult:
    """Verify a receipt under the issuer-authentication profile.

    Steps run in order and abort on first failure. Absence of a proof is a
    failure, never a skip -- a signature checker that silently no-ops on
    unsigned input is the single most common way schemes like this break.
    """
    # 1. Proof present and well formed.
    if not isinstance(receipt, dict):
        raise VerificationError(
            FailureCode.MALFORMED_ISSUER_PROOF, "receipt is not an object"
        )
    proof = receipt.get(PROOF_KEY)
    if proof is None:
        raise VerificationError(
            FailureCode.MISSING_ISSUER_PROOF,
            "receipt carries no issuer_proof; profile requires one",
        )
    if not isinstance(proof, dict):
        raise VerificationError(
            FailureCode.MALFORMED_ISSUER_PROOF, "issuer_proof is not an object"
        )
    for field in _REQUIRED_PROOF_FIELDS:
        value = proof.get(field)
        if not isinstance(value, str) or not value:
            raise VerificationError(
                FailureCode.MALFORMED_ISSUER_PROOF,
                f"issuer_proof.{field} missing or not a non-empty string",
            )
    signed_at = proof.get("signed_at")
    if signed_at is not None and not isinstance(signed_at, str):
        raise VerificationError(
            FailureCode.MALFORMED_ISSUER_PROOF, "issuer_proof.signed_at is not a string"
        )

    algorithm = proof["algorithm"]
    issuer_id = proof["issuer_id"]
    key_id = proof["key_id"]

    # 2. Algorithm is registered and supported. No fallback on unknown values.
    if algorithm not in SUPPORTED_ALGORITHMS:
        raise VerificationError(
            FailureCode.UNSUPPORTED_ALGORITHM,
            f"algorithm {algorithm!r} is not in the profile registry",
        )

    # 3. Resolve against the configured trust store. No network, and a key
    #    carried inside the receipt is ignored -- it would certify itself.
    trusted: TrustedKey = trust_store.resolve(issuer_id, key_id)

    # 4. Resolved key's algorithm must match the asserted one.
    if trusted.algorithm != algorithm:
        raise VerificationError(
            FailureCode.ALGORITHM_MISMATCH,
            f"receipt asserts {algorithm!r}, trusted key is {trusted.algorithm!r}",
        )

    # 5. Base-spec integrity: recompute the digest over the payload.
    if PAYLOAD_KEY not in receipt:
        raise VerificationError(
            FailureCode.MALFORMED_ISSUER_PROOF, f"receipt has no {PAYLOAD_KEY!r}"
        )
    recomputed = content_digest(receipt[PAYLOAD_KEY])
    asserted = receipt.get("content_digest")
    if asserted != recomputed:
        raise VerificationError(
            FailureCode.DIGEST_MISMATCH,
            f"payload digest {recomputed} does not match asserted {asserted}",
        )

    # 6. Verify the signature over the canonical signing object.
    to_verify = signing_object(
        algorithm=algorithm,
        content_digest_value=recomputed,
        issuer_id=issuer_id,
        key_id=key_id,
        signed_at=signed_at,
    )
    try:
        signature = b64u_decode(proof["signature"])
    except Exception:
        raise VerificationError(
            FailureCode.INVALID_SIGNATURE, "signature is not valid base64url"
        ) from None

    public_key = Ed25519PublicKey.from_public_bytes(trusted.public_key)
    try:
        public_key.verify(signature, canonicalize(to_verify))
    except InvalidSignature:
        raise VerificationError(
            FailureCode.INVALID_SIGNATURE, "signature does not verify under trusted key"
        ) from None

    # 7. All checks passed.
    return VerificationResult(issuer_id=issuer_id, key_id=key_id, algorithm=algorithm)
