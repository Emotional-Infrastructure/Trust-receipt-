"""JCS canonicalization tests, including the RFC 8785 reference values."""

import unittest

from trust_receipt_reference.jcs import JCSError, canonicalize


class TestNumbers(unittest.TestCase):
    def test_rfc8785_number_examples(self):
        # RFC 8785 s3.2.2.3 -- the ECMAScript Number::toString cases that most
        # often diverge between implementations.
        cases = [
            (0, "0"),
            (-0.0, "0"),
            (1, "1"),
            (1.0, "1"),
            (10.0, "10"),
            (4.50, "4.5"),
            (2e-3, "0.002"),
            (333333333.33333329, "333333333.3333333"),
            (1e30, "1e+30"),
            (1e-27, "1e-27"),
            (1e21, "1e+21"),
            (1e20, "100000000000000000000"),
            (1e-6, "0.000001"),
            (1e-7, "1e-7"),
            (-1.5, "-1.5"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(canonicalize(value), expected.encode())

    def test_rfc8785_composite_example(self):
        value = {
            "numbers": [333333333.33333329, 1e30, 4.50, 2e-3, 1e-27],
            "literals": [None, True, False],
        }
        self.assertEqual(
            canonicalize(value),
            b'{"literals":[null,true,false],'
            b'"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27]}',
        )

    def test_non_finite_rejected(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(JCSError):
                    canonicalize(bad)


class TestStrings(unittest.TestCase):
    def test_minimal_escaping(self):
        self.assertEqual(canonicalize('quote:"'), b'"quote:\\""')
        self.assertEqual(canonicalize("back:\\"), b'"back:\\\\"')
        self.assertEqual(canonicalize("tab:\t"), b'"tab:\\t"')
        self.assertEqual(canonicalize("nl:\n"), b'"nl:\\n"')
        # Solidus is NOT escaped by JCS.
        self.assertEqual(canonicalize("a/b"), b'"a/b"')
        # Other control characters use lowercase \u00xx.
        self.assertEqual(canonicalize("\x0f"), b'"\\u000f"')

    def test_non_ascii_is_literal_utf8(self):
        self.assertEqual(canonicalize("€"), '"€"'.encode("utf-8"))
        self.assertEqual(canonicalize("☃"), '"☃"'.encode("utf-8"))


class TestOrdering(unittest.TestCase):
    def test_keys_sorted(self):
        self.assertEqual(
            canonicalize({"b": 1, "a": 2, "C": 3}), b'{"C":3,"a":2,"b":1}'
        )

    def test_ordering_is_utf16_code_unit(self):
        # A non-BMP character sorts *below* U+FFFD under UTF-16 code-unit
        # ordering (its surrogates start at 0xD800) but above it by code
        # point. This is the case that separates a correct JCS from a
        # sorted(dict) approximation.
        canonical = canonicalize({"\U0001f600": 1, "�": 2}).decode()
        self.assertTrue(canonical.index("\U0001f600") < canonical.index("�"))

    def test_nested_objects_sorted_recursively(self):
        self.assertEqual(
            canonicalize({"z": {"b": 1, "a": 2}}), b'{"z":{"a":2,"b":1}}'
        )

    def test_array_order_preserved(self):
        self.assertEqual(canonicalize([3, 1, 2]), b"[3,1,2]")


class TestRejections(unittest.TestCase):
    def test_non_string_key_rejected(self):
        with self.assertRaises(JCSError):
            canonicalize({1: "a"})

    def test_unsupported_type_rejected(self):
        with self.assertRaises(JCSError):
            canonicalize({"a", "b"})


if __name__ == "__main__":
    unittest.main()
