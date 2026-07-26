"""The bundled conformance vectors must all pass against this implementation.

This is the same check an independent implementer runs, exercised in CI so the
vectors and the implementation cannot drift apart unnoticed.
"""

import json
import unittest
from pathlib import Path

from trust_receipt_reference.conformance import default_vectors_dir, run_vectors

VECTORS = default_vectors_dir()


class TestVectors(unittest.TestCase):
    def test_all_vectors_pass(self):
        outcomes = run_vectors(VECTORS)
        failures = [str(o) for o in outcomes if not o.passed]
        self.assertEqual(failures, [], "\n".join(failures))

    def test_manifest_matches_files_on_disk(self):
        manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))
        listed = {v["id"] for v in manifest["vectors"]}
        on_disk = {
            p.stem for p in VECTORS.glob("*.json")
            if p.name not in {"manifest.json", "trust-store.json"}
        }
        self.assertEqual(listed, on_disk)

    def test_negative_vectors_declare_a_failure_code(self):
        manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))
        for vector in manifest["vectors"]:
            if vector["expect"] == "fail":
                with self.subTest(vector=vector["id"]):
                    self.assertIn("failure_code", vector)

    def test_suite_covers_every_failure_code(self):
        from trust_receipt_reference.errors import FailureCode

        manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))
        covered = {v.get("failure_code") for v in manifest["vectors"]}
        # MALFORMED_ISSUER_PROOF is exercised by the unit tests rather than a
        # vector; every other code must have a vector behind it.
        expected = {c.value for c in FailureCode} - {
            FailureCode.MALFORMED_ISSUER_PROOF.value
        }
        self.assertTrue(expected <= covered, f"uncovered: {expected - covered}")

    def test_vectors_are_reproducible(self):
        # Regenerating must not change the tree; otherwise a reviewer cannot
        # tell a real change from generator noise.
        import subprocess
        import sys

        repo = Path(__file__).resolve().parents[1]
        before = {p.name: p.read_bytes() for p in VECTORS.glob("*.json")}
        subprocess.run(
            [sys.executable, str(repo / "tools" / "generate_vectors.py")],
            check=True, capture_output=True,
        )
        after = {p.name: p.read_bytes() for p in VECTORS.glob("*.json")}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
