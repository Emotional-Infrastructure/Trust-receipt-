# Non-Human Identity Governance and Connector Data Protection

**Research and development workstream**  
**Logged:** July 25, 2026  
**Priority:** High  
**Status:** Active — Phase 1 research baseline released

## Purpose

Study and develop governance protections for non-human identities that access, process, transfer, infer from, or act on organizational and customer data.

Non-human identities include AI agents, service accounts, bots, APIs, workloads, automated integrations, and third-party connectors. These identities can operate with significant access while remaining less visible and less accountable than human users.

## Core problem

Organizations may not be able to answer, in real time:

- Which human or non-human identity accessed the data
- Which organization created or operates that identity
- Whose authority the identity is acting under
- What data, tools, systems, and actions it can reach
- Whether its permissions remain necessary and proportionate
- Where information moved through connectors or third parties
- Whether a human reviewed a consequential action
- How access can be stopped, traced, challenged, or remedied

The governing principle is that an automated identity must never receive implicit trust or inherit a person’s full authority merely because that person initiated a task.

## Research objective

Develop an identity-governance model that makes non-human activity uniquely identifiable, purpose-bound, minimally authorized, continuously monitored, and attributable to a named human and organizational owner.

## Phase 1 release

**Completed:** July 25, 2026  
**Release:** Non-Human Identity Governance Package v0.1

The first research baseline now includes:

- A candidate control profile with 21 normative controls
- A threat model and risk register covering 17 non-human identity risks
- Three conformance classes and 28 positive and negative tests
- Eight retail use cases involving agents, connectors, customer data, payments, health-related information, and third parties
- A standards mapping across 12 primary frameworks, standards, and protocols
- Machine-readable schemas for identity, bounded authority grants, and Trust Receipt evidence
- An operational workbook for ownership, scoring, evidence collection, testing, and reassessment

This release establishes a testable architecture built around four distinct records: service identity, instance identity, authority grant, and action receipt.

## Protection requirements

The proposed model should require:

1. A unique identity for every agent, bot, service account, workload, and connector
2. A named human owner and accountable organizational function
3. Documented purpose, data scope, tool scope, action scope, and expiration
4. Least-privilege and time-limited authorization
5. Short-lived, rotated, securely managed credentials
6. Separation between human credentials and machine credentials
7. Pre-execution checks for consequential or externally visible actions
8. Human approval when defined risk thresholds are reached
9. Continuous monitoring for anomalous access, delegation, and data movement
10. Complete logs of identity, authority, evidence, action, handoff, and outcome
11. Automatic suspension, expiration, and emergency revocation
12. A clear review, correction, and remedy pathway for affected people

## Trust Receipt integration

Extend the AI Trust Receipt to record:

- Human or non-human actor type
- Unique actor and session identifiers
- Operating organization and third-party provider
- Delegating human or system
- Authority source and permitted purpose
- Data sources and data classifications accessed
- Connector, tool, and action scopes
- Human-review requirement and reviewer decision
- Execution status, outcome, and downstream handoffs
- Expiration, revocation, and remedy information

The receipt should be generated through a pre-execution governance gate for consequential actions. If identity, authority, purpose, required evidence, or human review cannot be established, the action should pause or escalate.

## Research questions

1. How can a system prove whether the actor was human, automated, or operating through a third party?
2. How should human authority be delegated to an AI agent without transferring unrestricted access?
3. How can permissions remain bound to a specific purpose, task, duration, and data scope?
4. How should organizations detect and govern agent-to-agent delegation?
5. What must customers be told when a connector or third-party AI receives their information?
6. How can organizations trace, revoke, delete, or classify residual risk for data shared historically?
7. What evidence demonstrates that human oversight was real rather than nominal?
8. Which controls should be tested before deployment and continuously after deployment?

## Deliverable status

| Deliverable | Status after v0.1 |
|---|---|
| Non-Human Identity Governance Policy | Next release |
| Identity and Authority Taxonomy | Research baseline completed |
| Non-Human Identity Risk Register | Research baseline completed |
| Human-to-Agent Delegation and Access-Control Matrix | Candidate controls and authority schema completed; workflow matrix next |
| Connector and Third-Party Data-Flow Inventory | Template requirements defined; operational inventory next |
| AI Trust Receipt schema extension | v0.1 schema completed |
| Pre-execution control requirements | Candidate controls completed |
| Conformance and negative-test suite | v0.1 suite completed |
| Monitoring, revocation, and incident-response procedure | Control requirements defined; operating procedure next |
| Regulatory, standards, and contractual applicability crosswalk | Standards mapping completed; jurisdiction-specific legal review next |
| Retail implementation case study | Eight scenarios completed; implementation pilot next |

## Next research cycle

1. Pilot the model against one low-risk and one consequential retail workflow.
2. Develop canonical example records and automated schema-validation fixtures.
3. Define signing, integrity, retention, deletion, and revocation-propagation requirements.
4. Create the operating policy, exception process, incident procedure, and evidence-retention schedule.
5. Conduct independent technical, privacy, legal, accessibility, and human-factors review.

## Success condition

An organization should be able to produce timely evidence showing who or what acted, which authority permitted the action, what data and systems were reached, what constraints applied, whether human review occurred, what outcome followed, and how the action can be stopped or challenged.

This workstream is a proposed governance and research initiative. Its controls must be tested and mapped to applicable legal, regulatory, contractual, and organizational requirements before any claim of compliance or certification.
