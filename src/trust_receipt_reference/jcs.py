"""RFC 8785 JSON Canonicalization Scheme (JCS).

Canonicalization is the foundation the signature rests on: issuer and verifier
must agree byte-for-byte on the signing input, or honest receipts fail to
verify. The two places independent implementations diverge are number
formatting and key ordering, so both are pinned here rather than left to the
host language's JSON encoder.
"""

from __future__ import annotations

import math
from typing import Any

__all__ = ["canonicalize", "JCSError"]


class JCSError(ValueError):
    """Raised when a value has no canonical JCS representation."""


# RFC 8785 requires the ECMAScript Number::toString algorithm. Python's repr
# gives the same shortest-round-trip digits, but formats the exponent
# differently, so the digits are re-laid-out here per the ES6 rules.
def _es6_number(value: float | int) -> str:
    f = float(value)
    if math.isnan(f) or math.isinf(f):
        raise JCSError("NaN and Infinity have no JCS representation")
    if f == 0.0:
        return "0"  # also normalises -0.0

    negative = f < 0
    f = abs(f)

    repr_ = repr(f)
    if "e" in repr_:
        mantissa, _, exponent = repr_.partition("e")
        exponent = int(exponent)
    else:
        mantissa, exponent = repr_, 0

    int_part, _, frac_part = mantissa.partition(".")
    all_digits = int_part + frac_part
    significant = all_digits.lstrip("0")
    leading_zeros = len(all_digits) - len(significant)

    # n is the position of the decimal point relative to the significant
    # digits: value == 0.<significant> * 10**n
    n = len(int_part) - leading_zeros + exponent
    digits = significant.rstrip("0") or "0"
    k = len(digits)

    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        sign = "+" if e >= 0 else "-"
        head = digits[0] if k == 1 else digits[0] + "." + digits[1:]
        out = f"{head}e{sign}{abs(e)}"

    return "-" + out if negative else out


_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\f": "\\f",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


def _es6_string(value: str) -> str:
    out = ['"']
    for ch in value:
        escape = _ESCAPES.get(ch)
        if escape is not None:
            out.append(escape)
        elif ch < "\x20":
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


# RFC 8785 sorts object keys by UTF-16 code unit, which differs from Python's
# native code-point ordering once non-BMP characters are involved.
def _utf16_sort_key(key: str) -> bytes:
    return key.encode("utf-16-be", errors="surrogatepass")


def _serialize(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return _es6_string(value)
    if isinstance(value, int):  # bool already handled above
        return str(value)
    if isinstance(value, float):
        return _es6_number(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_serialize(item) for item in value) + "]"
    if isinstance(value, dict):
        # Validate before sorting: the sort key calls str.encode, so a
        # non-string key would otherwise surface as an AttributeError rather
        # than a JCSError.
        for key in value:
            if not isinstance(key, str):
                raise JCSError(f"object keys must be strings, got {type(key).__name__}")
        parts = [
            _es6_string(key) + ":" + _serialize(value[key])
            for key in sorted(value, key=_utf16_sort_key)
        ]
        return "{" + ",".join(parts) + "}"
    raise JCSError(f"no JCS representation for {type(value).__name__}")


def canonicalize(value: Any) -> bytes:
    """Return the RFC 8785 canonical UTF-8 encoding of ``value``."""
    return _serialize(value).encode("utf-8")
