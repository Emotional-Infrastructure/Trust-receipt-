"""Conformance vector runner.

Kept in the package rather than in the test suite so that anyone who installs
the library can run the vectors against it without cloning, and so a second
implementation has an executable definition of "passing" rather than a prose
description of one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .errors import VerificationError
from .issuer_auth import verify_receipt
from .trust_store import TrustStore

__all__ = ["VectorOutcome", "run_vectors", "default_vectors_dir"]


def default_vectors_dir() -> Path:
    """Vectors shipped inside the package, falling back to the source tree."""
    packaged = Path(__file__).resolve().parent / "vectors"
    if packaged.is_dir():
        return packaged
    return Path(__file__).resolve().parents[2] / "vectors"


@dataclass
class VectorOutcome:
    id: str
    description: str
    passed: bool
    detail: str

    def __str__(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        return f"[{mark}] {self.id} -- {self.description}{'' if self.passed else f': {self.detail}'}"


def run_vectors(vectors_dir: str | Path | None = None) -> list[VectorOutcome]:
    directory = Path(vectors_dir) if vectors_dir else default_vectors_dir()
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    store = TrustStore.from_file(directory / manifest["trust_store"])

    outcomes: list[VectorOutcome] = []
    for spec in manifest["vectors"]:
        vector = json.loads((directory / f"{spec['id']}.json").read_text(encoding="utf-8"))
        expect_pass = spec["expect"] == "pass"
        expected_code = spec.get("failure_code")

        try:
            result = verify_receipt(vector["receipt"], store)
        except VerificationError as exc:
            if expect_pass:
                outcomes.append(
                    VectorOutcome(spec["id"], spec["description"], False,
                                  f"expected verification to succeed, got {exc.code}")
                )
            elif exc.code.value != expected_code:
                outcomes.append(
                    VectorOutcome(spec["id"], spec["description"], False,
                                  f"expected {expected_code}, got {exc.code.value}")
                )
            else:
                outcomes.append(
                    VectorOutcome(spec["id"], spec["description"], True, exc.code.value)
                )
        else:
            if expect_pass:
                outcomes.append(
                    VectorOutcome(spec["id"], spec["description"], True,
                                  f"verified as {result.issuer_id}")
                )
            else:
                outcomes.append(
                    VectorOutcome(spec["id"], spec["description"], False,
                                  f"expected {expected_code}, but verification succeeded")
                )
    return outcomes
