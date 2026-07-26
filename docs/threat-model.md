# Threat Model — expansion draft

> **Status of this document.** Written without access to the Trust-Receipts
> repository. Section 1 (adversaries), Section 2 (trust boundaries), and the
> register structure in Section 3 are derived from the problem domain and should
> transfer with light editing. The specific register entries carry `[VERIFY]`
> markers wherever a claim depends on what the spec actually says — resolve each
> against the real text before publishing.

## 0. Scope

This model covers the receipt as an artifact: its construction by an issuer, its
transport and storage, and its verification by a relying party. It does not
cover the correctness of the underlying AI action a receipt describes. A receipt
attests that an action was recorded with given contents; it does not attest that
the action was correct, authorized, or wise. That distinction is load-bearing and
belongs in the spec body, not only here.

## 1. Adversary set

Each adversary is stated as capability, not identity. A single real party may
occupy several rows.

| ID | Adversary | Capabilities | Cannot |
|----|-----------|--------------|--------|
| **A1** | Passive observer | Reads receipts in transit or at rest | Modify, forge |
| **A2** | Active network attacker | Intercepts, reorders, replays, drops, modifies in transit | Break the hash primitive |
| **A3** | Malicious relying party | Holds valid receipts; presents them out of context, selectively, or after the fact | Forge issuer state |
| **A4** | Compromised issuer host | Full control of the issuing process at time of compromise: emits arbitrary well-formed receipts | Retroactively alter receipts already distributed and independently held |
| **A5** | Issuer insider | Legitimate access to issuing credentials; emits backdated or false-content receipts | Break primitives |
| **A6** | Archive/storage operator | Deletes, withholds, reorders, or selectively returns stored receipts | Forge content that verifies |
| **A7** | Compromised verifier | Reports false verification results to its own users | Alter receipts held by others |
| **A8** | Supply-chain attacker | Compromises the reference implementation, its dependencies, or its distribution channel | — (this is the broadest adversary; see R6) |

Two observations worth stating explicitly in the spec:

- **A4 and A5 are not defended against by tamper-evidence.** A receipt signed by
  a compromised or malicious issuer is cryptographically indistinguishable from
  an honest one. Tamper-evidence protects against modification *after* issuance,
  not against dishonesty *at* issuance. Anything stronger requires external
  anchoring (Section 4).
- **A6 is not defended against at all by a per-receipt scheme.** Suppression and
  selective disclosure are invisible to a verifier holding one receipt. Detecting
  them requires either a transparency log or an issuer-side sequence commitment.

## 2. Trust boundaries

    ┌───────────────────────────────────────────────┐
    │ Issuer domain                                 │
    │  action → receipt construction → signing      │  ← A4, A5
    └───────────────────┬───────────────────────────┘
                        │  BOUNDARY 1: issuance
                        ▼
    ┌───────────────────────────────────────────────┐
    │ Transport / storage                           │  ← A1, A2, A6
    └───────────────────┬───────────────────────────┘
                        │  BOUNDARY 2: presentation
                        ▼
    ┌───────────────────────────────────────────────┐
    │ Verifier / relying party                      │  ← A3, A7
    └───────────────────────────────────────────────┘

**Explicit trust statement.** A verifier that successfully validates a receipt
learns exactly this:

1. The receipt's content digest matches its payload — the payload has not been
   modified since the digest was computed.
2. *(Only with the issuer-authentication profile in force)* The receipt was
   signed by a key the verifier already trusts for this issuer.

It does **not** learn: that the payload is true; that the described action
occurred; that the issuer was uncompromised at issuance; that no other receipts
were suppressed; that the timestamp is accurate. Each of these is a residual
risk below, not a property of the scheme.

Everything inside the issuer domain is trusted by assumption. The spec should say
so in these words — an unstated trust assumption reads as an oversight, a stated
one reads as a design decision.

## 3. Residual risk register

Each entry: what remains exposed, which adversaries realize it, what a deployer
can do today, and the roadmap gate that closes or narrows it. Gate references
assume the v0.2.0 target described in the current roadmap. `[VERIFY]`

| ID | Residual risk | Adversaries | Compensating control available today | Gate |
|----|---------------|-------------|--------------------------------------|------|
| **R1** | **No issuer authentication.** A conforming receipt demonstrates integrity relative to an expected digest the verifier already holds. It carries no evidence of *who* issued it. Any party can construct a well-formed receipt with any issuer identifier. | A2, A3, A4, A5 | Transport-level authentication (mTLS); out-of-band digest distribution over an authenticated channel | **v0.2.0** — issuer-authentication profile normative; conformance vectors fail closed on unauthenticated issuer |
| **R2** | **No freshness or replay defence.** A valid receipt stays valid indefinitely and can be re-presented in a context it was not issued for. | A2, A3 | Relying party records receipt identifiers and rejects repeats; bind receipts to a caller-supplied nonce | v0.3.0 `[VERIFY]` |
| **R3** | **Timestamps are issuer-asserted.** No external time anchor. A4/A5 can backdate freely. | A4, A5 | RFC 3161 timestamp token alongside the receipt | v0.3.0 `[VERIFY]` |
| **R4** | **Suppression and selective disclosure are undetectable.** Nothing commits an issuer to the *set* of receipts it produced. | A4, A5, A6 | Issuer-side hash chain or append-only log with periodic published head | Not scheduled — state this plainly |
| **R5** | **No key revocation or rotation semantics.** Even once R1 closes, a compromised key stays trusted until every verifier updates out of band. | A4, A5 | Short key validity windows; out-of-band revocation | v0.2.x, alongside R1 |
| **R6** | **Reference implementation is a trusted component.** A verifier running a compromised implementation gets whatever answer the attacker chose. | A8 | Independent reimplementation; verify against published conformance vectors; pin and audit dependencies | Partly closed by a second-language implementation |
| **R7** | **Canonicalization ambiguity.** If two implementations serialize the same logical receipt differently, digests diverge and honest receipts fail to verify — or, worse, differ in ways an attacker can steer. | A2, A8 | Mandate one canonicalization (RFC 8785 JCS) and test it with adversarial vectors | v0.2.0 with R1 — signature and canonicalization must land together |

**R1 is the item to foreground.** It is the one a hostile reviewer opens with,
and the current prose already concedes it. Numbering it, binding it to a gate,
and naming its compensating control converts the concession into a control — the
document then shows a known, tracked, mitigated limitation rather than a gap
someone else found.

## 4. Out of scope, stated deliberately

- Correctness or safety of the underlying AI action
- Confidentiality of receipt contents (receipts are integrity-protected, not encrypted)
- Availability of any issuer or archive
- Legal or evidentiary weight in any jurisdiction
- Non-repudiation in the strong sense — achievable only once R1 and R3 both close

## 5. Suggested placement

`docs/threat-model.md` as the normative home, with the spec body carrying a
short pointer plus the Section 2 trust statement inline. The trust statement is
the part readers most need at the point of use; the register is reference
material.
