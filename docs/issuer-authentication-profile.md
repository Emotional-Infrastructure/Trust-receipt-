# Issuer Authentication Profile — draft

> **Status.** Written without access to the repository. The design is grounded in
> the named RFCs, not in your existing code. Field names, the receipt's current
> shape, and what `service/src/crypto.mjs` already implements all need
> reconciling — every such point is marked `[VERIFY]`. Treat this as a structure
> to argue with, not text to paste.

## 1. Purpose

Closes residual risk **R1**. Without this profile a conforming receipt shows
tamper-evidence relative to a digest the verifier already trusts, and says
nothing about origin. With it, a receipt carries evidence binding its contents to
a key the verifier trusts for a named issuer.

The distinction to hold onto: this profile gets you **attributable**, not
**non-repudiable**. Non-repudiation additionally needs a trusted time anchor
(R3) and revocation semantics (R5). Claiming the stronger word before those land
is the kind of overclaim that costs more credibility than the feature earns.

## 2. Conformance language

Key words per RFC 2119 / RFC 8174. An implementation is **profile-conforming**
only if it implements every MUST in Sections 4–7. An implementation MAY conform
to the base specification without this profile; it MUST NOT then describe its
receipts as authenticated, attributed, or signed.

## 3. Design constraints

1. **Fail closed.** A verifier operating with the profile in force MUST reject a
   receipt that lacks a valid issuer proof. Absence of a signature is a failure,
   never a skip. This is where most signature schemes actually break.
2. **No downgrade.** Algorithm and key identifier MUST be inside the signed
   material. An attacker who can edit unsigned bytes must not be able to steer
   the verifier's algorithm choice.
3. **Canonical before signed.** Signing input MUST be produced by one mandatory
   canonicalization. Two implementations disagreeing on serialization is R7, and
   it presents as spurious verification failures that erode trust in the tool.
4. **Detached from payload semantics.** The signature covers the canonical
   digest and profile metadata, not a re-serialization of the whole document —
   so adding non-normative fields later doesn't invalidate existing receipts.
   `[VERIFY]` against how your digest is currently computed.

## 4. Canonicalization (normative)

Signing input MUST be the UTF-8 encoding of the RFC 8785 (JCS) canonical form of
the **signing object** defined in Section 5.2.

RFC 8785 is the right choice here over ad-hoc key sorting because it pins number
formatting and string escaping, which are the two places independent
implementations diverge in practice. If the current implementation uses
`JSON.stringify` with sorted keys, that is *nearly* JCS but differs on numeric
edge cases — worth an explicit decision rather than an accident. `[VERIFY]`

## 5. Receipt structure

### 5.1 New field

A profile-conforming receipt MUST carry a top-level `issuer_proof` object.
`[VERIFY: name — align with existing field conventions]`

```json
{
  "issuer_proof": {
    "issuer_id":  "https://issuer.example/trust-receipts",
    "key_id":     "2026-07-a3f1",
    "algorithm":  "ed25519",
    "signature":  "base64url-no-padding",
    "signed_at":  "2026-07-25T11:53:00Z"
  }
}
```

| Field | Type | Req | Semantics |
|-------|------|-----|-----------|
| `issuer_id` | string (URI) | MUST | Stable issuer identifier. A URI for namespacing; dereferencing is NOT required and a verifier MUST NOT fetch it as part of verification. |
| `key_id` | string | MUST | Identifies the key within `issuer_id`. Opaque; verifiers MUST NOT parse it. |
| `algorithm` | string | MUST | From the registry in §6. |
| `signature` | string | MUST | base64url, no padding (RFC 4648 §5). |
| `signed_at` | string | SHOULD | RFC 3339 UTC. Issuer-asserted — see R3; a verifier MUST NOT treat it as trusted time. |

### 5.2 Signing object

The signature is computed over the JCS canonical form of exactly:

```json
{
  "algorithm":      "<algorithm>",
  "content_digest": "<the receipt's existing content digest>",
  "issuer_id":      "<issuer_id>",
  "key_id":         "<key_id>",
  "signed_at":      "<signed_at, omitted if absent>"
}
```

Note what this achieves: `algorithm` and `key_id` are inside the signed bytes, so
constraint 3 holds. `content_digest` reuses the existing integrity mechanism
rather than replacing it — the profile layers on top and the base spec is
unchanged. `[VERIFY: exact digest field name and encoding]`

## 6. Algorithm registry

| Identifier | Algorithm | Status |
|------------|-----------|--------|
| `ed25519` | Ed25519, RFC 8032 | REQUIRED |
| `ecdsa-p256-sha256` | ECDSA P-256 + SHA-256, FIPS 186-4 | OPTIONAL |

Every profile-conforming implementation MUST support `ed25519`. A verifier
encountering an unrecognized identifier MUST fail closed — never fall back.

Ed25519 as the mandatory floor is the right call given
`service/tools/generate-issuer-keypair.mjs` already exists `[VERIFY: confirm it
generates Ed25519]`, and it avoids ECDSA's nonce-reuse footgun. The P-256 option
exists only for HSM and FIPS deployments that cannot do Ed25519.

## 7. Verification procedure (normative)

A verifier with the profile in force MUST, in order, and MUST abort on first failure:

1. Confirm `issuer_proof` is present and every MUST field of §5.1 is present and
   well-formed. **Absent proof → FAIL.**
2. Confirm `algorithm` is in the §6 registry and is supported. **Unknown → FAIL,
   no fallback.**
3. Resolve (`issuer_id`, `key_id`) against the verifier's configured trust store.
   **Not found → FAIL.** The verifier MUST NOT fetch keys over the network as
   part of this step, and MUST NOT accept a key carried in the receipt.
4. Confirm the resolved key's algorithm equals `algorithm`. **Mismatch → FAIL**
   (blocks algorithm substitution).
5. Verify base-spec integrity: recompute the content digest and compare. **Mismatch → FAIL.**
6. Reconstruct the §5.2 signing object, canonicalize per §4, verify `signature`.
   **Invalid → FAIL.**
7. Only if all six pass: report verified, and report the authenticated
   `issuer_id`. A verifier MUST NOT report a receipt as verified without also
   reporting which issuer it was verified against.

Step 3's no-network rule matters: a verifier that fetches keys named by the
receipt authenticates nothing, since an attacker controlling `issuer_id` controls
the key. Trust must come from configuration, not from the artifact.

## 8. Conformance vectors

The profile is not shippable without these. Each is a `(receipt, trust store,
expected outcome)` triple; **every negative case must produce a distinguishable
failure code**, not a generic false — that's what makes a second implementation's
failures diagnosable.

| # | Vector | Expected |
|---|--------|----------|
| 1 | Valid receipt, key in store | PASS, reports `issuer_id` |
| 2 | Valid, minimal — `signed_at` omitted | PASS |
| 3 | **No `issuer_proof` at all** | FAIL `missing_issuer_proof` — *the load-bearing vector* |
| 4 | Signature valid, but signed by a key not in store | FAIL `unknown_key` |
| 5 | Payload mutated after signing | FAIL `digest_mismatch` |
| 6 | `issuer_proof.signature` truncated / corrupted | FAIL `invalid_signature` |
| 7 | `algorithm` changed post-signing (`ed25519` → `ecdsa-p256-sha256`) | FAIL `algorithm_mismatch` |
| 8 | `algorithm` set to unregistered `"none"` | FAIL `unsupported_algorithm` |
| 9 | `key_id` swapped to another valid key of same issuer | FAIL `invalid_signature` |
| 10 | `issuer_id` swapped, signature otherwise valid | FAIL `invalid_signature` |
| 11 | Public key embedded in receipt, absent from store | FAIL `unknown_key` — MUST NOT self-certify |
| 12 | Canonicalization edge: key ordering, unicode escapes, `1.0` vs `1` | PASS — same digest across implementations |
| 13 | Signature valid over a *different* receipt's digest (transplant) | FAIL `digest_mismatch` |

Vectors 3, 8, and 11 are the fail-closed tests. An implementation passing 1, 2,
5, 6 but failing 3 has built a signature checker that silently no-ops on
unsigned input — a common and severe bug, and precisely what an independent
conformance run should catch.

Vector 12 is what makes a second-language implementation feasible at all.

## 9. Migration

- Base spec unchanged; profile is additive and OPTIONAL at the spec level.
- Verifiers SHOULD expose profile enforcement as explicit configuration with
  **enforcement on by default**. A default-off security control is off.
- A transition mode accepting unsigned receipts with a loud warning MAY exist but
  MUST NOT be the default and MUST be documented as non-conforming.
- Version the profile independently (`trust-receipt-issuer-auth/1`) so the
  algorithm registry can evolve without a base-spec revision.

## 10. Implementation checklist

- [ ] JCS canonicalization, shared by issuer and verifier (one code path, not two)
- [ ] Signing-object construction per §5.2
- [ ] Trust store: config-driven map of (`issuer_id`, `key_id`) → public key + algorithm
- [ ] Verification per §7, aborting in order, with distinct failure codes
- [ ] All 13 vectors as fixtures, negative cases asserting the *specific* code
- [ ] Schema updated: `issuer_proof` with field-level constraints
- [ ] Threat model R1 moved from open to gated-closed, R5 opened for revocation
- [ ] Docs: state plainly that this delivers attribution, not non-repudiation
