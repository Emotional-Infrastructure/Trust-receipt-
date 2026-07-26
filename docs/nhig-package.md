# Non-Human Identity Governance Package

Governance records and a conformance harness for AI agents, service accounts,
workloads, bots, APIs, and connectors.

One of two halves of this repository. The other is the issuer-authentication
profile and its Python reference implementation, described in the [root
README](../README.md). That profile establishes that a trusted issuer signed a
receipt; this package establishes whether the action the receipt describes was
authorized, bounded, reviewed, and revocable to begin with. They meet at
signing — see [Integrity](#integrity) below.

**Version:** 0.1 · **Status:** Research draft · **Author:** Brittany Wright

The design rule the package is built around:

> Every consequential machine action should be attributable to a unique
> non-human identity, a bounded and revocable authority grant, an accountable
> human or organizational owner, and a durable action receipt.

This is a research and control-design artifact. It is not a certification, a
legal opinion, a compliance determination, or a representation that a system is
safe.

## Quick start

```bash
pip install -e .       # the reference implementation, used for example signing
npm install
npm run build          # workbook check, schemas, integrity, conformance
npm test               # 116 checks
```

Requires Node 20+ and Python 3.9+.

## What is here

| Path | What it holds |
| --- | --- |
| `docs/NHIG_Control_Profile_v0.1.md` | The normative profile: identity model, threat model, 21 controls, three conformance classes, standards mapping |
| `docs/Non-Human_Identity_Governance_Research_Workstream.md` | The research workstream this package came out of |
| `docs/NHIG_Package_Overview_v0.1.md` | The v0.1 package overview as released |
| `docs/CHANGELOG.md` | What the harness adds, and one schema correction |
| `schemas/` | The three record schemas (JSON Schema 2020-12) |
| `workbook/` | The operational workbook, plus `workbook/data/` as JSON and CSV |
| `examples/cases/` | Nine worked cases, each declaring the outcome the harness must reach |
| `examples/invalid/` | Records that must be rejected, with the expected error |
| `examples/trust-store.json` | Public keys for the example signatures |
| `tools/extract_workbook.py` | Workbook to JSON and CSV |
| `tools/validate.mjs` | Meta-schema and record validation |
| `tools/conformance.mjs`, `tools/lib/` | The governance invariant engine |
| `tools/sign_examples.py`, `tools/verify_examples.py` | Example signing and verification |
| `test/`, `tests/test_example_integrity.py` | Test suites |

## The four records

The package keeps apart four things organizations routinely collapse into a
single claim of "authorized":

1. **Service identity** — what agent, workload, bot, API client, or connector is
   registered.
2. **Instance identity** — which running instance did the work.
3. **Authority grant** — who delegated which actions, resources, purposes,
   limits, and duration.
4. **Action receipt** — what happened, under which authority, with which data
   and tools, whether human review was meaningful, and how the result can be
   stopped, corrected, or challenged.

Three schemas cover them:

| Schema | Record |
| --- | --- |
| `nhi_identity.schema.json` | A governed non-human identity |
| `nhi_authority_grant.schema.json` | A bounded, delegated authority grant |
| `trust_receipt_nhi_extension.schema.json` | A Trust Receipt for a governed action |

Neither the identity record nor the grant carries secret material. Credential
entries hold metadata and a reference to an approved secret store.

## Schema validity is not conformance

A record can satisfy every schema constraint and still describe an action that
was unauthorized, unreviewed, stale, or privilege-amplifying. That gap is the
subject of section 4 of the control profile, and it is why this repository has
two separate checks.

`npm run validate` answers *is this record well formed?*

`npm run conformance` answers *does this workflow hold together?* It implements
the mechanically checkable part of the ten governing invariants in section 7:

| Invariant | Check | Controls |
| --- | --- | --- |
| INV-01 | No anonymous execution — actor registered, instance distinguishable, identity active | NHIG-01, 02 |
| INV-02 | No ambient authority — grant resolves, covers the action, valid at decision time | NHIG-06, 07 |
| INV-03 | No human credential inheritance — secret references, not secrets; sane credential lifetimes | NHIG-05 |
| INV-04 | No privilege amplification — child grant scopes, limits, and lifetime within the parent's | NHIG-07 |
| INV-05 | No invisible delegation — contiguous chain, resolvable grants, no cycles, within depth budget | NHIG-08 |
| INV-06 | No unreviewed high-consequence execution — review completed, by an authorized reviewer, before effect | NHIG-12, 13 |
| INV-07 | No unlogged consequential action — integrity block well formed, ordered timestamps, remedy present | NHIG-15, 19 |
| INV-08 | No indefinite identity — future review dates, grants that do not outlive their subject | NHIG-17 |
| INV-09 | No silent scope expansion — tools and data inside registered scopes, inference and derived sensitivity contained | NHIG-09, 10, 11 |
| INV-10 | Fail closed on critical uncertainty — invalid authority or unapproved tools must not resolve to allow | NHIG-12 |

Findings carry a severity. A **violation** is a broken MUST and fails the build.
An **advisory** is an unmet SHOULD, or evidence too thin to decide, and is
reported without failing.

## Example cases

Each directory under `examples/cases/` is one workflow: the identities, the
grants, and the receipt. `case.json` declares what the harness must conclude —
either `conformant`, or `non_conformant` with the exact invariants it violates.
Over-reporting fails a case just as loudly as under-reporting, so a check that
starts firing spuriously is caught.

**Conformant**

| Case | What it shows |
| --- | --- |
| `RET-01-order-lookup` | The low-risk pilot. A read under a live bounded grant, no consequential action, complete receipt |
| `RET-02-loyalty-freeze` | The consequential pilot. Gate requires review, an authorized reviewer approves before execution, aggregated data raises sensitivity but review contains it, reversal and appeal paths work |
| `RET-08-vendor-email-delegation` | Two-hop delegation inside its budget, with a strictly narrower child grant and a gated irreversible external send |

**Non-conformant** — every record still passes its schema

| Case | Failure | Invariants |
| --- | --- | --- |
| `CT-010-delegation-amplification` | Child grant claims delete authority and a rate limit the parent never held | INV-04 |
| `CT-011-delegation-depth-exceeded` | Chain takes two hops on a budget of one | INV-04, INV-05 |
| `CT-016-prohibited-inference` | Broad grant permits inference the registered identity forbids; sensitivity assessed after the decision | INV-09 |
| `CT-018-freeze-without-review` | Freeze executes when the review queue times out | INV-06, INV-10 |
| `CT-021-fail-open-under-uncertainty` | Gate returns allow while its own checks were unavailable | INV-10 |
| `T-10-stale-authority` | Session keeps acting on a grant that expired two hours earlier | INV-02 |

Run one case on its own:

```bash
node tools/conformance.mjs RET-02-loyalty-freeze
```

## Workbook

`workbook/NHIG_Governance_Package_v0.1.xlsx` is the authoring surface for the
control profile, risk register, conformance tests, standards mapping, and
retail cases. `tools/extract_workbook.py` flattens it into `workbook/data/` as
JSON and CSV, so the content can be diffed in review and read by tests.

```bash
npm run workbook:extract   # rewrite workbook/data/ from the .xlsx
npm run workbook:check     # fail if the committed extraction is stale
```

`test/workbook.test.mjs` holds the workbook and the profile prose to each
other: control ids and titles must match, conformance class membership must
match section 11, every test, risk, standard, and retail case must reference
controls that exist, every control must be covered by a test, and risk-to-threat
numbering must stay aligned.

## Integrity

The example grants and receipts are really signed. Each record's `integrity`
block carries an Ed25519 signature over the RFC 8785 canonical form of a
signing object that binds the record's content digest to the signing
algorithm, the key id, and the record type:

```json
{
  "canonicalization_method": "JCS (RFC 8785)",
  "content_digest": "sha-256:<hex over JCS(record without its integrity block)>",
  "key_id": "key-northstar-receipts-2026-07",
  "record_type": "trust_receipt_nhi_extension",
  "signature_algorithm": "Ed25519"
}
```

The canonicalizer is `src/trust_receipt_reference/jcs.py` — the same one the
issuer-authentication profile uses. A second copy would be a second set of
number-formatting and key-ordering bugs.

```bash
npm run sign:examples      # re-sign after editing an example
npm run verify:integrity   # verify every example, failing closed
```

Algorithm, key id, and record type sit *inside* the signed bytes so an attacker
editing unsigned bytes cannot steer the verifier's algorithm choice, point it
at another key, or replay a grant's proof onto a receipt. Verification rejects
with a distinct code per failure — `digest_mismatch`, `invalid_signature`,
`unknown_key`, `record_type_mismatch`, `unsupported_algorithm`,
`unsupported_canonicalization`, `missing_integrity`, `malformed_integrity` —
because "rejected for the right reason" and "rejected by accident" are
different results. `tests/test_example_integrity.py` exercises each one.

Signing is deterministic from fixed seeds, so re-signing produces a
byte-identical tree and CI asserts it. The keys exist to make the examples
reproducible; they are not secret and must not be used for anything.

**Open:** this binds keys by `key_id` alone. The issuer-authentication profile
binds by `(issuer_id, key_id)`, which is the stronger form — an attacker who
controls an issuer identifier must not thereby control which key it resolves
to. The v0.1 `integrity` block has no issuer field and is a closed schema, so
reconciling the two integrity models is still to do.

## Conformance classes

- **Class I — Identified and auditable.** Unique identity, owner, inventory,
  lifecycle, authentication, attributable logs.
- **Class II — Controlled and revocable.** Class I plus bounded authorization,
  purpose and data limits, delegation controls, connector governance,
  monitoring, effective revocation.
- **Class III — Consequential-action governance.** Class II plus pre-execution
  policy gates, meaningful human oversight where required, customer disclosure,
  action receipts, remedy, stronger verification.

Conformance is claimable only against a defined system boundary, version,
environment, evidence period, and test set. A passing run of this harness is
evidence about records, not a finding about a deployed system, and does not
establish legal compliance, fairness, model accuracy, or overall safety.

## Known limits

- Signatures bind by `key_id` only, not `(issuer_id, key_id)` — see
  [Integrity](#integrity). The two integrity models in this repository are not
  yet reconciled.
- A verified signature is attribution, not non-repudiation. It shows a key the
  verifier already trusted signed this record. It does not establish when that
  happened, that the key was uncompromised, or that sibling records were not
  suppressed.
- The harness reads records. It cannot observe whether a real system produced
  them honestly — a signed receipt attests to who recorded a claim, not to the
  claim being true.
- Several invariants are only partly mechanizable. Whether human oversight was
  *meaningful* (NHIG-13) is checked as structure — reviewer identified,
  authority confirmed, review before effect — which is necessary but not
  sufficient.
- The workbook's risk scores are stated planning assumptions, not measurements.

`docs/CHANGELOG.md` lists what else remains open from the v0.1 next-release
priorities.

## Standards direction

Informed by NIST AI RMF 1.0, NIST CSF 2.0, NIST SP 800-207, SP 800-162, SP
800-53 Rev. 5, OAuth security and token-exchange guidance (RFC 9700, RFC 8693),
SCIM, SPIFFE, ISO/IEC 42001, and NIST's February 2026 draft concept paper on
software and AI-agent identity and authorization.

The NIST concept paper is an active research direction, not a final standard.
Any external claim should distinguish source requirements from this package's
proposed controls. Full citations are in section 16 of the control profile.
