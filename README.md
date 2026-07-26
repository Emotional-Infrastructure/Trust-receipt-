# Trust Receipt — issuer-authentication profile (draft)

A working reference implementation of an **issuer-authentication profile** for
Trust Receipts: tamper-evident records of consequential AI actions that also
carry evidence of *who issued them*.

```
13/13 conformance vectors passing · 40 unit tests · one runtime dependency
```

## What this repository is, and is not

**Read this first.** The Trust Receipt specification and its existing
implementation live in a different repository. This one contains a draft
profile addressing a single named gap in that work — issuer authentication —
built independently and **not yet reconciled against the specification proper**.

| This repository | Not this repository |
|---|---|
| A draft profile for issuer authentication | The Trust Receipt specification |
| A working Python implementation of that profile | The existing operational service |
| 13 conformance vectors, executable | A released or versioned artifact |
| Design notes under `docs/` | A verification baseline for any tagged release |

Field names, the digest field, and the receipt shape used here are **proposals**.
They will need reconciling with the specification before any of this is
normative. Nothing here should be read as describing a release that exists.

### Also in this repository

The **Non-Human Identity Governance Package** — a candidate control profile,
three record schemas, and a conformance harness for AI agents, service
accounts, workloads, bots, APIs, and connectors. It answers a question one
layer up from this profile: not *did a trusted issuer sign this receipt*, but
*was the action the receipt describes authorized, bounded, reviewed, and
revocable in the first place*.

See [`docs/nhig-package.md`](docs/nhig-package.md). The two halves meet at
signing: the governance package's example grants and receipts are signed and
verified with the RFC 8785 canonicalizer and Ed25519 implementation in
`src/trust_receipt_reference/`, rather than a second copy of it.

## The gap this closes

A receipt with only a content digest demonstrates integrity *relative to a
digest the verifier already trusts*. It says nothing about origin: anyone can
construct a well-formed receipt bearing any issuer identifier. That is the
difference between a receipt and a claim.

This profile adds a signature binding the digest to a key the verifier trusts
for a named issuer. Precisely what that buys:

> A verified receipt shows that **a key the verifier already trusted signed this
> digest**. It does not establish *when* that happened (the timestamp is
> issuer-asserted), that the key was uncompromised at signing, or that sibling
> receipts were not suppressed.

That is **attribution**, not non-repudiation. Non-repudiation additionally
requires a trusted time anchor and revocation semantics, both still open. The
distinction is kept deliberately throughout — see [`docs/threat-model.md`](docs/threat-model.md).

## Quick start

```bash
pip install -e .
trust-receipt conformance
```

```
[PASS] 01-valid -- Valid receipt, signing key present in trust store
[PASS] 03-missing-proof -- No issuer_proof at all; profile must reject rather than skip
...
13/13 vectors passed
```

Verify a single receipt:

```bash
trust-receipt verify receipt.json --trust-store vectors/trust-store.json
```

Library use:

```python
from trust_receipt_reference import TrustStore, verify_receipt, VerificationError

store = TrustStore.from_file("vectors/trust-store.json")
try:
    result = verify_receipt(receipt, store)
    print(f"verified, issued by {result.issuer_id}")
except VerificationError as exc:
    print(f"rejected: {exc.code}")   # e.g. FailureCode.MISSING_ISSUER_PROOF
```

## Design decisions worth arguing with

**Canonicalization is RFC 8785 (JCS), not sorted-key `json.dumps`.** The two
places independent implementations diverge are number formatting and key
ordering. JCS pins both. Key ordering is by UTF-16 code unit, which differs
from Python's native code-point ordering once non-BMP characters appear —
`tests/test_jcs.py` covers the case that separates a correct implementation
from an approximation.

**Algorithm and key ID sit inside the signed bytes.** An attacker who can edit
unsigned bytes must not be able to steer the verifier's algorithm or key
choice. Vectors 07 and 08 exercise this.

**Verification fails closed, always.** A missing `issuer_proof` is a failure,
never a skip. A signature checker that silently no-ops on unsigned input is the
most common way schemes like this break, and vector 03 exists specifically to
catch it.

**Trust comes from configuration, never from the artifact.** The verifier does
no network I/O, and a public key embedded in a receipt is ignored — it would
certify itself. Vector 11 covers this.

**Every failure is a distinct code.** `missing_issuer_proof`, `unknown_key`,
`algorithm_mismatch`, `digest_mismatch`, `invalid_signature`,
`unsupported_algorithm`, `malformed_issuer_proof`. A bare `False` makes
"rejected for the right reason" indistinguishable from "rejected by accident",
which is exactly what an independent conformance run needs to tell apart.

**The signature covers the digest, not the whole document.** Non-normative
fields can be added later without invalidating receipts already issued.

## Layout

| Path | Contents |
|---|---|
| `src/trust_receipt_reference/jcs.py` | RFC 8785 canonicalization |
| `src/trust_receipt_reference/issuer_auth.py` | Signing and the 7-step verification procedure |
| `src/trust_receipt_reference/trust_store.py` | Configured trust anchors; no network I/O |
| `src/trust_receipt_reference/errors.py` | Failure codes |
| `src/trust_receipt_reference/conformance.py` | Vector runner, shipped in the wheel |
| `vectors/` | 13 conformance vectors + manifest + trust store |
| `tools/generate_vectors.py` | Deterministic regeneration of `vectors/` |
| `docs/` | Threat model, profile specification, packaging notes |

## Conformance vectors

Thirteen vectors, each a `(receipt, trust store, expected outcome)` triple.
Negative vectors assert a *specific* failure code.

| # | Vector | Expected |
|---|---|---|
| 01 | Valid, key in store | pass |
| 02 | Valid, `signed_at` omitted | pass |
| 03 | **No `issuer_proof`** | `missing_issuer_proof` |
| 04 | Valid signature, key not configured | `unknown_key` |
| 05 | Payload mutated after signing | `digest_mismatch` |
| 06 | Signature truncated | `invalid_signature` |
| 07 | Algorithm differs from trusted key's | `algorithm_mismatch` |
| 08 | Unregistered algorithm `"none"` | `unsupported_algorithm` |
| 09 | `key_id` swapped to another trusted key | `invalid_signature` |
| 10 | `issuer_id` swapped to another issuer | `invalid_signature` |
| 11 | Receipt carries its own public key | `unknown_key` |
| 12 | Canonicalization edges: unicode, escapes, `1e21`, `-0.0` | pass |
| 13 | Proof transplanted from another receipt | `digest_mismatch` |

Vectors 03, 08 and 11 are the fail-closed tests. An implementation passing 01,
02, 05 and 06 but failing 03 has built a signature checker that accepts
unsigned input.

Generation is deterministic — fixed key seeds, frozen timestamps — so
regenerating produces a byte-identical tree and CI can assert it.

The keys in `vectors/` are generated from hardcoded seeds and exist purely to
make the fixtures reproducible. They are not secret and must never be used for
anything.

## Independent implementation

The vectors are the point. If you are implementing this in another language,
`vectors/manifest.json` is the executable definition of conformance, and vector
12 is what makes cross-language agreement testable at all.

**Failures are more useful than successes here.** If a vector disagrees with
your reading of the profile, that is a defect in this repository until shown
otherwise — please open an issue.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover -s tests -v   # 40 tests
.venv/bin/python tools/generate_vectors.py          # regenerate vectors/
```

## Status

Draft. Unreviewed. Not reconciled with the Trust Receipt specification. The
cryptography is standard (Ed25519, RFC 8032; SHA-256; RFC 8785) but the
composition has had no external scrutiny, and a profile that has been reviewed
by nobody should be treated accordingly.
