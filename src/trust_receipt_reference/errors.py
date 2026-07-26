"""Verification failure codes.

Every negative outcome is a distinct code rather than a bare ``False``. This is
what makes an independent implementation's failures diagnosable: a maintainer
reading a bug report can tell "rejected for the right reason" from "rejected by
accident", and a conformance run can assert the *specific* reason each negative
vector fails.
"""

from __future__ import annotations

from enum import Enum

__all__ = ["FailureCode", "VerificationError"]


class FailureCode(str, Enum):
    MISSING_ISSUER_PROOF = "missing_issuer_proof"
    MALFORMED_ISSUER_PROOF = "malformed_issuer_proof"
    UNSUPPORTED_ALGORITHM = "unsupported_algorithm"
    UNKNOWN_KEY = "unknown_key"
    ALGORITHM_MISMATCH = "algorithm_mismatch"
    DIGEST_MISMATCH = "digest_mismatch"
    INVALID_SIGNATURE = "invalid_signature"

    def __str__(self) -> str:  # pragma: no cover - display helper
        return self.value


class VerificationError(Exception):
    """Raised when verification fails, carrying the specific failure code."""

    def __init__(self, code: FailureCode, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code.value}: {detail}" if detail else code.value)
