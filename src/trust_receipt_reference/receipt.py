"""Receipt payload digest -- the base-specification integrity mechanism.

The issuer-authentication profile layers on top of this rather than replacing
it: the signature covers the digest, not a re-serialization of the whole
document, so non-normative fields can be added later without invalidating
receipts already issued.
"""

from __future__ import annotations

import hashlib
from typing import Any

from .jcs import canonicalize

__all__ = ["content_digest", "PAYLOAD_KEY", "PROOF_KEY"]

PAYLOAD_KEY = "payload"
PROOF_KEY = "issuer_proof"
DIGEST_PREFIX = "sha-256:"


def content_digest(payload: Any) -> str:
    """Return ``sha-256:<hex>`` over the JCS canonical form of ``payload``."""
    digest = hashlib.sha256(canonicalize(payload)).hexdigest()
    return DIGEST_PREFIX + digest
