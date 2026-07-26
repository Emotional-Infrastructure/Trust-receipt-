"""Integrity of the NHIG example records.

The governance package's example grants and receipts are signed with the same
canonicalizer as the issuer-authentication profile. These tests assert the
signatures are real and that verification fails closed, which is the property
that separates a signature check from decoration.
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT / "src"))

from sign_examples import CASES_DIR, build_integrity, classify  # noqa: E402
from verify_examples import (  # noqa: E402
    VerificationFailure,
    load_trust_store,
    verify,
)


def signed_records():
    """Every example record that carries an integrity block."""
    for path in sorted(CASES_DIR.glob("*/*.json")):
        if path.name == "case.json":
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        kind = classify(record)
        if kind in (None, "identity"):
            continue
        yield path.relative_to(CASES_DIR), record, kind


class ExampleIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trust_store = load_trust_store()
        cls.records = list(signed_records())

    def test_examples_exist(self):
        self.assertGreater(len(self.records), 0, "no signed example records found")

    def test_every_example_verifies(self):
        for name, record, kind in self.records:
            with self.subTest(record=str(name)):
                verify(record, kind, self.trust_store)

    def test_signatures_are_committed_current(self):
        # Catches an example edited without re-running the signer.
        for name, record, kind in self.records:
            with self.subTest(record=str(name)):
                self.assertEqual(
                    record["integrity"],
                    build_integrity(record, kind),
                    f"{name} has a stale signature; run tools/sign_examples.py",
                )

    def _reject(self, record, kind, expected_code):
        with self.assertRaises(VerificationFailure) as caught:
            verify(record, kind, self.trust_store)
        self.assertEqual(caught.exception.code, expected_code)

    def _a_receipt(self):
        for _, record, kind in self.records:
            if kind == "receipt":
                return copy.deepcopy(record)
        self.fail("no receipt among the examples")

    def _a_grant(self):
        for _, record, kind in self.records:
            if kind == "grant":
                return copy.deepcopy(record)
        self.fail("no grant among the examples")

    def test_rejects_mutated_payload(self):
        receipt = self._a_receipt()
        receipt["execution"]["status"] = "not_executed"
        self._reject(receipt, "receipt", "digest_mismatch")

    def test_rejects_forged_record_hash(self):
        receipt = self._a_receipt()
        receipt["integrity"]["record_hash"] = "f" * 64
        self._reject(receipt, "receipt", "digest_mismatch")

    def test_rejects_corrupt_signature(self):
        receipt = self._a_receipt()
        receipt["integrity"]["signature"] = receipt["integrity"]["signature"][:-4] + "AAAA"
        self._reject(receipt, "receipt", "invalid_signature")

    def test_rejects_missing_integrity(self):
        # A verifier that skips unsigned input checks nothing at all.
        receipt = self._a_receipt()
        del receipt["integrity"]
        self._reject(receipt, "receipt", "missing_integrity")

    def test_rejects_algorithm_downgrade(self):
        receipt = self._a_receipt()
        receipt["integrity"]["signature_algorithm"] = "none"
        self._reject(receipt, "receipt", "unsupported_algorithm")

    def test_rejects_unknown_key(self):
        receipt = self._a_receipt()
        receipt["integrity"]["key_id"] = "key-not-in-the-store"
        self._reject(receipt, "receipt", "unknown_key")

    def test_rejects_grant_key_used_on_a_receipt(self):
        receipt = self._a_receipt()
        receipt["integrity"]["key_id"] = "key-northstar-grants-2026-07"
        self._reject(receipt, "receipt", "record_type_mismatch")

    def test_rejects_proof_transplanted_between_record_types(self):
        receipt = self._a_receipt()
        grant = self._a_grant()
        grant["integrity"] = receipt["integrity"]
        self._reject(grant, "grant", "record_type_mismatch")

    def test_rejects_unsupported_canonicalization(self):
        receipt = self._a_receipt()
        receipt["integrity"]["canonicalization_method"] = "sorted-keys json.dumps"
        self._reject(receipt, "receipt", "unsupported_canonicalization")


if __name__ == "__main__":
    unittest.main()
