"""Trust store: the set of (issuer_id, key_id) pairs a verifier accepts.

Trust comes from configuration, never from the artifact under inspection. A
verifier that fetched a key named by the receipt, or accepted one embedded in
it, would authenticate nothing at all -- an attacker controlling ``issuer_id``
would control the key it resolves to. Nothing in this module touches the
network, and that is a design property rather than an omission.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from .errors import FailureCode, VerificationError

__all__ = ["TrustedKey", "TrustStore"]

SUPPORTED_ALGORITHMS = frozenset({"ed25519"})


def b64u_decode(value: str) -> bytes:
    """Decode unpadded base64url (RFC 4648 s5)."""
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def b64u_encode(value: bytes) -> str:
    """Encode as unpadded base64url (RFC 4648 s5)."""
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


@dataclass(frozen=True)
class TrustedKey:
    issuer_id: str
    key_id: str
    algorithm: str
    public_key: bytes

    @property
    def handle(self) -> tuple[str, str]:
        return (self.issuer_id, self.key_id)


class TrustStore:
    def __init__(self, keys: list[TrustedKey] | None = None) -> None:
        self._keys: dict[tuple[str, str], TrustedKey] = {}
        for key in keys or []:
            self.add(key)

    def add(self, key: TrustedKey) -> None:
        self._keys[key.handle] = key

    def resolve(self, issuer_id: str, key_id: str) -> TrustedKey:
        """Look up a key, or fail closed with ``unknown_key``."""
        try:
            return self._keys[(issuer_id, key_id)]
        except KeyError:
            raise VerificationError(
                FailureCode.UNKNOWN_KEY,
                f"no configured key for issuer_id={issuer_id!r} key_id={key_id!r}",
            ) from None

    def __len__(self) -> int:
        return len(self._keys)

    def __iter__(self) -> Iterator[TrustedKey]:
        return iter(self._keys.values())

    @classmethod
    def from_dict(cls, data: dict) -> "TrustStore":
        store = cls()
        for entry in data.get("keys", []):
            store.add(
                TrustedKey(
                    issuer_id=entry["issuer_id"],
                    key_id=entry["key_id"],
                    algorithm=entry["algorithm"],
                    public_key=b64u_decode(entry["public_key"]),
                )
            )
        return store

    @classmethod
    def from_file(cls, path: str | Path) -> "TrustStore":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def to_dict(self) -> dict:
        return {
            "keys": [
                {
                    "issuer_id": k.issuer_id,
                    "key_id": k.key_id,
                    "algorithm": k.algorithm,
                    "public_key": b64u_encode(k.public_key),
                }
                for k in sorted(self._keys.values(), key=lambda k: k.handle)
            ]
        }
