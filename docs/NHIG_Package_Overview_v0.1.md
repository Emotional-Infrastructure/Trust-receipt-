# Non-Human Identity Governance Package

**Version:** 0.1  
**Status:** Research draft  
**Author:** Brittany Wright  
**Release date:** July 25, 2026

## Purpose

This package translates non-human identity risk into a candidate governance architecture for AI agents, service accounts, workloads, bots, APIs, and connectors.

The central design rule is:

> Every consequential machine action should be attributable to a unique non-human identity, a bounded and revocable authority grant, an accountable human or organizational owner, and a durable action receipt.

The package is designed for governance research, control design, internal assessment, tabletop exercises, and pilot implementation. It is not a certification, legal opinion, compliance determination, or representation that a system is safe.

## Package contents

| File | Purpose |
|---|---|
| `NHIG_Control_Profile_v0.1.md` | Normative candidate control profile, identity model, threat model, conformance classes, implementation sequence, and standards mapping |
| `NHIG_Governance_Package_v0.1.xlsx` | Operational workbook containing 21 controls, 17 risks, 28 conformance tests, 12 standards mappings, 8 retail cases, and editable scoring tables |
| `schemas/nhi_identity.schema.json` | Machine-readable record for a governed non-human identity |
| `schemas/nhi_authority_grant.schema.json` | Machine-readable record for bounded, delegated authority |
| `schemas/trust_receipt_nhi_extension.schema.json` | Machine-readable evidence record for identity, authority, data, tools, human oversight, outcome, and remedy |

## Architecture

The package separates four records that organizations commonly collapse:

1. **Service identity** — what system, agent, workload, bot, API, or connector is registered.
2. **Instance identity** — which running instance performed the work.
3. **Authority grant** — who or what delegated which actions, resources, purposes, limits, and duration.
4. **Action receipt** — what occurred, under which authority, with which data and tools, whether human review was meaningful, and how the result can be stopped, corrected, or challenged.

This separation is intended to prevent a system identity from being mistaken for permission, ownership, or evidence of a valid action.

## Recommended use

1. Inventory non-human identities, connectors, tools, data paths, credentials, owners, and downstream dependencies.
2. Assign each workflow a risk tier and determine its required conformance class.
3. Tailor the candidate controls without weakening the stated control objective.
4. Record implementation evidence and accountable ownership in the workbook.
5. Run the positive and negative conformance tests, including prompt-injection, stale authority, delegation amplification, and revocation propagation scenarios.
6. Reassess after material changes to the model, prompt, provider, connector, permission, tool, data source, runtime, or decision context.

## Conformance classes

- **Class I — Identified and auditable:** unique identity, owner, inventory, lifecycle, authentication, and attributable logs.
- **Class II — Controlled and revocable:** Class I plus bounded authorization, purpose and data limits, delegation controls, connector governance, monitoring, and effective revocation.
- **Class III — Consequential-action governance:** Class II plus pre-execution policy gates, meaningful human oversight where required, customer disclosure, action receipts, remedy, and stronger verification.

Conformance should be reported only for an explicitly defined system boundary, version, environment, and evidence period. Passing a test does not establish legal compliance, fairness, model accuracy, or overall safety.

## Validation completed for v0.1

- Workbook formulas were inspected for common spreadsheet errors.
- Workbook totals reconcile to 21 controls, 17 risks, 28 tests, 12 mapped sources, and 8 retail cases.
- Risk scoring uses editable likelihood and impact definitions with formula-driven inherent and residual levels.
- All three JSON files pass JSON syntax validation.
- The workbook was rendered sheet by sheet and visually reviewed.

Formal implementation validation, independent audit, and JSON Schema meta-schema validation remain future work.

## Standards direction

The package is a research synthesis informed by NIST AI RMF 1.0, NIST CSF 2.0, NIST SP 800-207, NIST SP 800-162, NIST SP 800-53 Rev. 5, OAuth security and token-exchange guidance, SCIM, SPIFFE, ISO/IEC 42001, and NIST's February 2026 draft concept paper on software and AI-agent identity and authorization.

The NIST concept paper is an active research and standardization direction, not a final standard. Any external claim should distinguish source requirements from this package's proposed controls.

## Next release priorities

- Pilot the schemas against one low-risk and one consequential retail workflow.
- Add canonical example records and test fixtures.
- Define cryptographic integrity and signing profiles for grants and receipts.
- Establish revocation propagation objectives and operational metrics.
- Add evidence-retention, privacy, and deletion rules by data class and jurisdiction.
- Conduct independent technical, privacy, accessibility, legal, and human-factors review.
