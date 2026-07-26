"""Signing and verification behaviour, including the fail-closed properties."""

import json
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from trust_receipt_reference import (
    FailureCode,
    TrustStore,
    TrustedKey,
    VerificationError,
    canonicalize,
    content_digest,
    sign_receipt,
    signing_object,
    verify_receipt,
)

ISSUER = "https://issuer.example/trust-receipts"
KEY_ID = "test-key"


def raw_public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def make_receipt():
    return {
        "spec_version": "0.1.1",
        "payload": {"action": "model.deploy", "outcome": "applied"},
    }


class Base(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
        self.store = TrustStore(
            [TrustedKey(ISSUER, KEY_ID, "ed25519", raw_public(self.private))]
        )
        self.signed = sign_receipt(
            make_receipt(),
            private_key=self.private,
            issuer_id=ISSUER,
            key_id=KEY_ID,
            signed_at="2026-07-25T11:53:00Z",
        )

    def assertFailsWith(self, receipt, code):
        with self.assertRaises(VerificationError) as ctx:
            verify_receipt(receipt, self.store)
        self.assertEqual(ctx.exception.code, code)


class TestRoundTrip(Base):
    def test_valid_receipt_verifies(self):
        result = verify_receipt(self.signed, self.store)
        self.assertTrue(result.verified)
        self.assertEqual(result.issuer_id, ISSUER)
        self.assertEqual(result.key_id, KEY_ID)

    def test_result_reports_issuer(self):
        # Reporting "verified" without naming the issuer would invite callers
        # to read integrity as attribution.
        result = verify_receipt(self.signed, self.store)
        self.assertEqual(result.issuer_id, ISSUER)

    def test_signed_at_is_optional(self):
        minimal = sign_receipt(
            make_receipt(), private_key=self.private, issuer_id=ISSUER, key_id=KEY_ID
        )
        self.assertNotIn("signed_at", minimal["issuer_proof"])
        self.assertTrue(verify_receipt(minimal, self.store).verified)

    def test_signing_is_deterministic(self):
        again = sign_receipt(
            make_receipt(),
            private_key=self.private,
            issuer_id=ISSUER,
            key_id=KEY_ID,
            signed_at="2026-07-25T11:53:00Z",
        )
        self.assertEqual(again["issuer_proof"]["signature"],
                         self.signed["issuer_proof"]["signature"])

    def test_survives_json_round_trip(self):
        reloaded = json.loads(json.dumps(self.signed))
        self.assertTrue(verify_receipt(reloaded, self.store).verified)


class TestFailClosed(Base):
    def test_missing_proof_is_rejected_not_skipped(self):
        bare = make_receipt()
        bare["content_digest"] = self.signed["content_digest"]
        self.assertFailsWith(bare, FailureCode.MISSING_ISSUER_PROOF)

    def test_null_proof_rejected(self):
        receipt = dict(self.signed)
        receipt["issuer_proof"] = None
        self.assertFailsWith(receipt, FailureCode.MISSING_ISSUER_PROOF)

    def test_empty_proof_object_rejected(self):
        receipt = dict(self.signed)
        receipt["issuer_proof"] = {}
        self.assertFailsWith(receipt, FailureCode.MALFORMED_ISSUER_PROOF)

    def test_algorithm_none_rejected(self):
        receipt = json.loads(json.dumps(self.signed))
        receipt["issuer_proof"]["algorithm"] = "none"
        self.assertFailsWith(receipt, FailureCode.UNSUPPORTED_ALGORITHM)

    def test_embedded_public_key_cannot_self_certify(self):
        rogue = Ed25519PrivateKey.from_private_bytes(bytes(range(64, 96)))
        receipt = sign_receipt(
            make_receipt(), private_key=rogue, issuer_id=ISSUER, key_id="rogue"
        )
        receipt["issuer_proof"]["public_key"] = "ignored-by-design"
        self.assertFailsWith(receipt, FailureCode.UNKNOWN_KEY)

    def test_empty_trust_store_rejects_everything(self):
        with self.assertRaises(VerificationError) as ctx:
            verify_receipt(self.signed, TrustStore())
        self.assertEqual(ctx.exception.code, FailureCode.UNKNOWN_KEY)


class TestTampering(Base):
    def test_payload_mutation_detected(self):
        receipt = json.loads(json.dumps(self.signed))
        receipt["payload"]["outcome"] = "rolled_back"
        self.assertFailsWith(receipt, FailureCode.DIGEST_MISMATCH)

    def test_digest_mutation_detected(self):
        receipt = json.loads(json.dumps(self.signed))
        receipt["content_digest"] = "sha-256:" + "0" * 64
        self.assertFailsWith(receipt, FailureCode.DIGEST_MISMATCH)

    def test_signature_corruption_detected(self):
        receipt = json.loads(json.dumps(self.signed))
        receipt["issuer_proof"]["signature"] = receipt["issuer_proof"]["signature"][:-6]
        self.assertFailsWith(receipt, FailureCode.INVALID_SIGNATURE)

    def test_signed_at_mutation_detected(self):
        # signed_at is inside the signing object, so editing it must break
        # the signature rather than silently changing the asserted time.
        receipt = json.loads(json.dumps(self.signed))
        receipt["issuer_proof"]["signed_at"] = "2020-01-01T00:00:00Z"
        self.assertFailsWith(receipt, FailureCode.INVALID_SIGNATURE)

    def test_issuer_id_swap_detected(self):
        other = "https://other.example/trust-receipts"
        self.store.add(TrustedKey(other, KEY_ID, "ed25519", raw_public(self.private)))
        receipt = json.loads(json.dumps(self.signed))
        receipt["issuer_proof"]["issuer_id"] = other
        self.assertFailsWith(receipt, FailureCode.INVALID_SIGNATURE)

    def test_key_id_swap_detected(self):
        second = Ed25519PrivateKey.from_private_bytes(bytes(range(32, 64)))
        self.store.add(TrustedKey(ISSUER, "second", "ed25519", raw_public(second)))
        receipt = json.loads(json.dumps(self.signed))
        receipt["issuer_proof"]["key_id"] = "second"
        self.assertFailsWith(receipt, FailureCode.INVALID_SIGNATURE)

    def test_algorithm_substitution_detected(self):
        self.store.add(
            TrustedKey(ISSUER, "mislabelled", "ecdsa-p256-sha256", raw_public(self.private))
        )
        receipt = sign_receipt(
            make_receipt(), private_key=self.private, issuer_id=ISSUER,
            key_id="mislabelled",
        )
        self.assertFailsWith(receipt, FailureCode.ALGORITHM_MISMATCH)

    def test_proof_transplant_detected(self):
        other = sign_receipt(
            {"spec_version": "0.1.1", "payload": {"action": "model.rollback"}},
            private_key=self.private, issuer_id=ISSUER, key_id=KEY_ID,
        )
        transplanted = json.loads(json.dumps(other))
        transplanted["payload"] = make_receipt()["payload"]
        self.assertFailsWith(transplanted, FailureCode.DIGEST_MISMATCH)


class TestSigningObject(unittest.TestCase):
    def test_algorithm_and_key_id_are_inside_signed_bytes(self):
        # The downgrade defence depends on this: if either field sat outside
        # the signed material, an attacker editing unsigned bytes could steer
        # the verifier's algorithm or key choice.
        obj = signing_object(
            algorithm="ed25519", content_digest_value="sha-256:ab",
            issuer_id=ISSUER, key_id=KEY_ID,
        )
        blob = canonicalize(obj)
        self.assertIn(b"ed25519", blob)
        self.assertIn(KEY_ID.encode(), blob)
        self.assertIn(ISSUER.encode(), blob)

    def test_signed_at_omitted_when_absent(self):
        self.assertNotIn("signed_at", signing_object(
            algorithm="ed25519", content_digest_value="sha-256:ab",
            issuer_id=ISSUER, key_id=KEY_ID,
        ))


class TestDigest(unittest.TestCase):
    def test_digest_is_key_order_independent(self):
        self.assertEqual(
            content_digest({"a": 1, "b": 2}), content_digest({"b": 2, "a": 1})
        )

    def test_digest_changes_with_content(self):
        self.assertNotEqual(content_digest({"a": 1}), content_digest({"a": 2}))

    def test_digest_is_prefixed(self):
        self.assertTrue(content_digest({"a": 1}).startswith("sha-256:"))


if __name__ == "__main__":
    unittest.main()
