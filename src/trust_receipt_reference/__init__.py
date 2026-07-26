"""Reference implementation of the Trust Receipt issuer-authentication profile.

Status: draft/proposal. See README.md for how this relates to the Trust
Receipt specification proper.
"""

from .errors import FailureCode, VerificationError
from .issuer_auth import (
    PROFILE_VERSION,
    VerificationResult,
    sign_receipt,
    signing_object,
    verify_receipt,
)
from .jcs import JCSError, canonicalize
from .receipt import content_digest
from .trust_store import TrustStore, TrustedKey

__version__ = "0.0.1"

__all__ = [
    "FailureCode",
    "JCSError",
    "PROFILE_VERSION",
    "TrustStore",
    "TrustedKey",
    "VerificationError",
    "VerificationResult",
    "__version__",
    "canonicalize",
    "content_digest",
    "sign_receipt",
    "signing_object",
    "verify_receipt",
]
