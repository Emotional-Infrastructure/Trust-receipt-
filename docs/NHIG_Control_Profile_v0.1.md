# Non-Human Identity Governance Control Profile

## AI Agents, Service Accounts, Workloads, Bots, APIs, and Connectors

**Short name:** NHIG-CP  
**Version:** 0.1  
**Status:** Research draft and candidate control profile  
**Author:** Brittany Wright  
**Date:** July 25, 2026

## Abstract

The Non-Human Identity Governance Control Profile establishes a testable governance baseline for software and artificial intelligence systems that authenticate, retrieve data, invoke tools, delegate authority, communicate externally, or take actions on behalf of people and organizations.

The profile addresses a specific control gap. Traditional identity and access management can establish that a credential was valid, but it does not necessarily establish whether an automated actor was distinguishable from a human, whether its authority remained bounded to the original purpose, whether downstream delegation expanded its privileges, whether sensitive data was aggregated or inferred beyond authorization, whether meaningful human oversight occurred before consequence, or whether an affected person received a usable record and remedy.

NHIG-CP treats every non-human actor as a governed principal. Each principal must be uniquely identifiable, attributable to an accountable owner, restricted to explicit data and action scopes, continuously evaluated, revocable, and capable of producing evidence of its authority and conduct.

## 1. Status and claim boundary

This document is a proposed governance and research artifact. It is not a law, certification, regulatory determination, or representation of compliance with any external standard. Organizations adopting the profile must conduct their own technical, legal, privacy, contractual, and sector-specific assessments.

The profile draws from established identity and cybersecurity principles while addressing an emerging field. NIST’s February 2026 concept paper on software and AI agent identity and authorization identifies agent identification, authentication, authorization, delegation, logging, non-repudiation, data-flow provenance, and prompt-injection containment as active implementation questions rather than settled requirements. NHIG-CP converts those questions into candidate controls that can be implemented, tested, and revised as standards mature.

## 2. Normative terminology

The terms **MUST**, **MUST NOT**, **REQUIRED**, **SHOULD**, **SHOULD NOT**, and **MAY** indicate the intended strength of a requirement. They are used consistently with the conventions in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174).

## 3. Scope

This profile applies to non-human identities that can access organizational or customer resources, including:

- AI agents and agent orchestrators
- Service accounts and machine accounts
- Software bots and robotic process automation
- API clients and automated integrations
- Cloud workloads, containers, functions, and microservices
- Third-party connectors and Model Context Protocol servers
- Autonomous or semi-autonomous security, support, retail, finance, health, education, and administrative systems

The profile governs identity and authority across the full action path:

1. Registration
2. Authentication and attestation
3. Authorization
4. Delegation
5. Data and tool access
6. Human review
7. Execution
8. Logging and receipt generation
9. Monitoring
10. Revocation, incident response, and remedy

The profile does not evaluate model accuracy, scientific validity, or legal compliance by itself. Those questions require separate evidence and domain-specific assessment.

## 4. Foundational distinction

An identity proves or asserts **who or what the actor is**. An authority grant defines **what that actor is permitted to do**. A policy decision determines **whether the proposed action is permitted in the current context**. A Trust Receipt records **what authority, evidence, data use, oversight, action, outcome, and remedy were attached to the decision**.

These functions are complementary and MUST NOT be collapsed into a single claim of “authorized” or “safe.”

## 5. Core identity model

Every governed automated action SHOULD be attributable through four linked records:

| Record | Function | Persistence |
| --- | --- | --- |
| Service identity | Identifies the registered agent, workload, bot, API client, or connector | Persistent |
| Instance identity | Identifies the specific deployment, session, run, or task instance | Ephemeral or bounded |
| Authority grant | Binds the actor to a delegator, purpose, resources, actions, and constraints | Time and purpose limited |
| Action receipt | Records the decision and outcome for a material action | Durable under retention policy |

An organization MUST be able to distinguish the human principal, non-human service identity, running instance, external provider, operating organization, and any downstream delegate.

```mermaid
flowchart TD
    A["Human or organizational principal"] --> B["Bounded authority grant"]
    B --> C["Registered non-human identity"]
    C --> D["Policy and oversight gate"]
    D --> E["Data, tool, or external action"]
    E --> F["Trust Receipt and audit record"]
```

## 6. Defined terms

**Accountable owner:** The named human responsible for the non-human identity’s authorized purpose, risk acceptance, periodic review, and retirement.

**Action scope:** The specific operations an identity may perform, including read, create, update, delete, send, approve, purchase, transfer, publish, or administer.

**Agent instance:** A bounded deployment, session, run, or task execution of an agent service.

**Authority grant:** A signed or otherwise integrity-protected record that binds a principal to permitted resources, data, tools, actions, purpose, time, and delegation conditions.

**Consequential action:** An action capable of materially affecting access, rights, finances, health, employment, education, reputation, safety, privacy, customer treatment, organizational operations, or a third party.

**Connector:** An integration that allows an AI or software system to retrieve data from or take actions in another service.

**Delegating principal:** The human or non-human identity that grants bounded authority to another identity.

**Human review:** A review conducted by a qualified person who receives the required evidence and context and has sufficient time and authority to pause, reject, modify, escalate, or reverse the proposed action.

**Non-human identity:** A digital identity assigned to software, an AI agent, workload, bot, API client, service account, integration, or connector.

**Operator:** The organization responsible for deploying or directing the identity in the relevant environment.

**Provider:** The organization supplying the model, software, service, connector, infrastructure, or identity technology.

**Purpose scope:** The documented business or operational purpose for which the authority was granted.

**Residual risk:** Risk remaining after controls are implemented and verified.

**Trust Receipt:** A durable governance artifact recording actor identity, authority, evidence, data use, oversight, action, outcome, handoffs, and remedy.

## 7. Governing invariants

1. **No anonymous execution.** A consequential action MUST NOT proceed without a verifiable actor and instance identity.
2. **No ambient authority.** Access MUST be explicitly granted for a bounded purpose, resource, action, and period.
3. **No human credential inheritance.** A non-human identity MUST NOT reuse or silently inherit a human password, session, browser credential, or unrestricted privilege set.
4. **No privilege amplification.** Delegated authority MUST NOT exceed the delegator’s authority or the original grant.
5. **No invisible delegation.** Every agent-to-agent or connector handoff MUST remain attributable across the delegation chain.
6. **No unreviewed high-consequence execution.** Actions meeting the organization’s human-review threshold MUST pause before effect.
7. **No unlogged consequential action.** Material decisions and external actions MUST generate an audit record and, where applicable, a user-legible receipt.
8. **No indefinite identity.** Every identity, instance, credential, and grant MUST have an owner, review date, and expiration or revocation condition.
9. **No silent scope expansion.** Changes in tools, data sources, models, providers, permissions, or intended purpose MUST trigger policy reevaluation.
10. **Fail closed on critical uncertainty.** Missing identity, expired authority, failed attestation, unavailable oversight, or broken logging MUST prevent or contain the action.

## 8. Risk tiers

| Tier | Description | Minimum disposition |
| --- | --- | --- |
| R0 | Isolated experimentation with synthetic or public data and no external action | Sandbox controls and basic logging |
| R1 | Low-sensitivity, read-only internal access with reversible outcomes | Registered identity, scoped access, monitoring, expiration |
| R2 | Sensitive read access or bounded, reversible write actions | Strong authentication, explicit delegation, enhanced logging, tested revocation |
| R3 | High-sensitivity data, external communication, financial or account action, customer impact, privilege delegation, or other consequential action | Pre-execution gate, qualified human review where required, Trust Receipt, remedy pathway |
| R4 | Unverifiable identity or authority, prohibited data use, uncontrolled delegation, irreversible high-consequence action without required review, or unacceptable residual risk | Block, quarantine, or redesign |

Organizations MUST document their own classification criteria and MUST NOT rely solely on the examples above.

## 9. Threat model

| ID | Threat | Governance failure |
| --- | --- | --- |
| T-01 | Orphaned identity | The identity remains active without a current owner or business purpose |
| T-02 | Excessive standing privilege | The identity holds broader or longer-lived access than the task requires |
| T-03 | Credential theft or replay | A token, secret, certificate, session, or assertion is reused by an unauthorized actor |
| T-04 | Human-agent identity confusion | A recipient cannot determine whether a human or automated actor performed the action |
| T-05 | Delegation amplification | A downstream agent gains authority not present in the original grant |
| T-06 | Prompt-injection-induced action | Malicious content alters tool use, data disclosure, or execution |
| T-07 | Connector exfiltration | Data crosses into an unapproved application, provider, tenant, or jurisdiction |
| T-08 | Aggregation sensitivity escalation | Combined low-sensitivity data produces a high-sensitivity profile or inference |
| T-09 | Agent-to-agent lateral movement | An agent delegates into systems outside the approved action path |
| T-10 | Stale authority | A prior task, session, consent, or credential is reused after its valid context ends |
| T-11 | Unattributable action | Logs cannot bind the action to the actor, authority, evidence, and outcome |
| T-12 | Provider or supply-chain compromise | A model, tool, connector, library, or identity provider behaves outside its trusted state |
| T-13 | Shadow automation | An unregistered bot, personal connector, or external agent enters an enterprise workflow |
| T-14 | Unauthorized inference or secondary use | Data is used to infer or decide something outside the authorized purpose |
| T-15 | Nominal human oversight | A reviewer lacks time, context, competence, independence, or authority to intervene |
| T-16 | Revocation failure | Access persists after suspension, credential rotation, personnel change, or incident |
| T-17 | Change-induced control drift | A model, prompt, tool, permission, or provider change invalidates prior controls |

## 10. Control requirements

### NHIG-01: Inventory and classification

Every non-human identity MUST be registered before production access. The registry MUST include a unique identifier, identity type, purpose, accountable owner, technical owner, operator, provider, environment, baseline risk tier, data classifications, tool and action scopes, review date, and expiration condition.

**Required evidence:** Current identity registry entry, ownership attestation, and scope record.  
**Failure response:** Deny production access or quarantine the unregistered identity.

### NHIG-02: Distinct service and instance identity

Persistent service identity and ephemeral instance identity MUST be distinguishable. Shared identifiers across unrelated agents, environments, tenants, or purposes MUST NOT be used for consequential actions.

**Required evidence:** Service identity, instance identifier, deployment identifier, and session or task identifier.  
**Failure response:** Reject the action when actor-to-instance attribution cannot be established.

### NHIG-03: Accountable ownership and separation of duties

Every identity MUST have a named human accountable owner. High-risk identities SHOULD separate business ownership, technical administration, policy approval, and audit review. A non-human identity MUST NOT be its own risk acceptor or final approver.

**Required evidence:** Ownership record, responsibility matrix, and approval history.  
**Failure response:** Suspend access when ownership lapses or incompatible duties are combined without an approved exception.

### NHIG-04: Authentication and runtime attestation

The system MUST authenticate the identity and SHOULD attest the approved workload, runtime, environment, deployment, software version, tool manifest, and other context proportionate to risk. Authentication failure or material attestation mismatch MUST block access.

**Required evidence:** Authentication event, issuer and audience, attestation reference, runtime metadata, and policy decision.  
**Failure response:** Deny, quarantine, rotate credentials, and investigate material mismatches.

### NHIG-05: Credential isolation and lifecycle

Non-human credentials MUST be unique, securely stored, rotated, revocable, and inaccessible to prompts, model context, ordinary logs, and user-visible output. Short-lived and sender-constrained credentials SHOULD be used where supported. Human passwords and unrestricted human sessions MUST NOT be assigned to automated actors.

**Required evidence:** Credential metadata without secret material, rotation history, secret-store reference, expiration, and revocation test.  
**Failure response:** Revoke affected credentials, terminate sessions, assess downstream grants, and investigate exposure.

### NHIG-06: Context-bound least privilege

Authorization MUST evaluate the actor, delegator, resource, data classification, proposed action, purpose, environment, time, risk tier, and relevant device or workload state. Default access MUST be denied. Authorization MUST be reevaluated when context materially changes.

**Required evidence:** Policy decision record and evaluated attributes.  
**Failure response:** Deny the requested operation or issue a narrower grant.

### NHIG-07: Explicit delegation and non-amplification

“On behalf of” execution MUST use an explicit authority grant linking the delegating principal to the non-human identity. The grant MUST specify purpose, resources, data, tools, actions, time, delegation depth, and review requirements. Delegation MUST NOT expand authority.

**Required evidence:** Authority grant, delegator identity, parent grant where applicable, scope comparison, and chain integrity reference.  
**Failure response:** Reject forged, expired, ambiguous, or privilege-amplifying grants.

### NHIG-08: Agent-to-agent delegation control

Every downstream delegation MUST be separately authorized and attributable. The system MUST preserve the full delegation chain, enforce maximum depth, prevent unknown or cyclic delegation, and ensure that downstream scopes are equal to or narrower than upstream scopes.

**Required evidence:** Ordered delegation chain, scope-difference result, depth evaluation, and downstream actor identity.  
**Failure response:** Stop the chain at the first unauthorized or unverifiable hop.

### NHIG-09: Data scope, provenance, and inference boundaries

Data access MUST be classified, purpose-bound, and limited to the minimum necessary inputs. The system MUST track material data sources and SHOULD reevaluate sensitivity when data is aggregated. Restricted inferences and secondary uses MUST be explicitly prohibited and technically enforced where feasible.

**Required evidence:** Data-flow record, source references, classifications, allowed operations, inferred-data classification, and purpose decision.  
**Failure response:** Redact, minimize, deny, or escalate when the requested data or inference exceeds scope.

### NHIG-10: Connector and third-party boundary control

Connectors MUST be inventoried, approved, and assigned an accountable owner. Read, write, delete, send, and administrative actions MUST be separately scoped. The organization MUST evaluate provider identity, requested permissions, data handling, tenant boundaries, retention, residency, incident obligations, and change controls.

**Required evidence:** Connector record, approved scopes, provider terms or agreement reference, access logs, and current authorization.  
**Failure response:** Block unapproved connectors, revoke excessive scopes, and contain unauthorized data movement.

### NHIG-11: Dynamic tool and configuration change control

New or changed tools, models, prompts, providers, scopes, and runtime configurations MUST trigger policy reevaluation. Material changes SHOULD invalidate prior approval until the revised configuration is assessed.

**Required evidence:** Versioned manifest, change record, impact assessment, test results, and renewed approval where required.  
**Failure response:** Revert, quarantine, or restrict the changed system.

### NHIG-12: Pre-execution governance gate

Before a consequential action executes, the system MUST evaluate actor identity, current authority, purpose, data and tool scope, evidence sufficiency, human-review requirements, risk thresholds, and receipt availability. Critical validation failure MUST stop or contain the action.

**Required evidence:** Gate decision, policy version, evaluated conditions, reason codes, and timestamp.  
**Failure response:** Pause, deny, or escalate. A receipt created only after an unauthorized action does not satisfy this control.

### NHIG-13: Meaningful human oversight

When human review is required, the reviewer MUST receive the evidence, context, uncertainty, policy limits, and expected consequences needed for judgment. The reviewer MUST have adequate time, competence, independence, and authority to pause, reject, modify, escalate, or reverse the action before effect.

**Required evidence:** Reviewer identity and role, materials presented, review time, decision, rationale, conflicts, and override or escalation record.  
**Failure response:** Treat unavailable, conflicted, overloaded, or powerless review as failed oversight.

### NHIG-14: Human and AI identity disclosure

Affected users SHOULD be told when they are interacting with or materially affected by an automated actor. For consequential interactions, disclosure MUST identify whether the actor is human or automated, the operating organization, relevant third-party provider, purpose, material data categories, action authority, and human contact or remedy path. Material handoffs MUST trigger renewed disclosure.

**Required evidence:** Disclosure event, interface or message version, handoff notice, and human-access route.  
**Failure response:** Pause the interaction or limit the action until required disclosure is available.

### NHIG-15: Tamper-evident logging and Trust Receipt

Consequential actions MUST be recorded in a durable and integrity-protected record. The record MUST bind actor and instance identity, delegation chain, authority source, policy decision, material evidence, data and tools used, human review, requested action, execution outcome, downstream handoffs, timestamps, and remedy information.

**Required evidence:** Audit record, Trust Receipt identifier, integrity reference, and retention classification.  
**Failure response:** Fail closed when required logging is unavailable, except where an approved safety procedure requires immediate containment and creates a backup record.

### NHIG-16: Continuous monitoring and drift detection

Organizations MUST monitor authentication failures, unusual resource access, permission changes, unexpected tools, data-volume anomalies, cross-tenant or cross-region movement, delegation changes, prompt-injection indicators, repeated overrides, and behavior outside the approved baseline.

**Required evidence:** Monitoring rules, alerts, investigations, baseline version, and response metrics.  
**Failure response:** Reduce privileges, suspend the identity, require human review, or isolate the workload according to severity.

### NHIG-17: Expiration, revocation, and kill capability

Identities, credentials, sessions, and authority grants MUST expire or be reviewable within defined periods. Organizations MUST be able to revoke the root identity and propagate revocation through active sessions and delegated grants within a documented service objective.

**Required evidence:** Expiration settings, revocation procedure, propagation results, and periodic test.  
**Failure response:** Contain connected systems and treat unrevoked access as an incident.

### NHIG-18: Retention, deletion, and offboarding

The organization MUST define retention and deletion rules for identity records, prompts, retrieved data, caches, embeddings, outputs, receipts, and audit logs. Offboarding MUST disable the identity, terminate credentials and grants, remove connector access, preserve required audit evidence, and document residual copies or legal holds.

**Required evidence:** Retention schedule, deletion event, offboarding checklist, and residual-data record.  
**Failure response:** Escalate unverified deletion or inaccessible downstream copies as residual risk.

### NHIG-19: Incident response and affected-party remedy

Incident procedures MUST support rapid identity suspension, credential revocation, delegation-chain tracing, data-flow reconstruction, action reversal where possible, affected-party notification where required, correction, appeal, and documented residual risk.

**Required evidence:** Incident record, containment timeline, traced identities and data flows, notification decision, corrective action, and remedy result.  
**Failure response:** Escalate unresolved authority, exposure, or customer impact to accountable leadership.

### NHIG-20: Testing and conformance

Organizations MUST test both successful and denied paths. Tests MUST include forged or unknown identities, expired credentials, excessive scopes, privilege-amplifying delegation, prompt injection, unauthorized connector use, data-aggregation sensitivity, unavailable human review, broken logging, revocation propagation, and incomplete receipt generation.

**Required evidence:** Versioned test suite, execution results, exceptions, corrective actions, and retest results.  
**Failure response:** Block production promotion for failed critical controls.

### NHIG-21: Provider and supply-chain governance

The organization MUST identify material models, tools, libraries, connectors, identity providers, and infrastructure components in the action path. Provider changes and security events MUST be assessed for identity, authorization, logging, data handling, and revocation impact.

**Required evidence:** Component and provider inventory, version records, assurance evidence, contract references, and change assessments.  
**Failure response:** Restrict, replace, or isolate components that cannot meet the required control level.

## 11. Conformance classes

### Class I: Identified and auditable

Required controls: NHIG-01, 02, 03, 05, 14, 15, 17, and 18.

Class I demonstrates inventory, attribution, baseline credential governance, disclosure, logging, and lifecycle management. It does not establish safe autonomous execution.

### Class II: Controlled and revocable

Required controls: All Class I controls plus NHIG-04, 06, 07, 08, 09, 10, 11, 16, and 21.

Class II demonstrates contextual authorization, bounded delegation, data and connector controls, monitoring, and revocation.

### Class III: Consequential-action governance

Required controls: All Class II controls plus NHIG-12, 13, 19, and 20.

Class III demonstrates pre-execution validation, meaningful human oversight, incident and remedy capability, and negative-path testing for consequential actions.

Conformance is claimable only against a defined system boundary, version, environment, evidence period, and test set. Passing this profile does not constitute legal compliance or external certification.

## 12. Minimum Trust Receipt fields

A receipt covering a non-human action SHOULD contain:

| Category | Required content |
| --- | --- |
| Actor | Human or non-human type, persistent identity, instance identity, operator, provider |
| Delegation | Delegator, authority source, parent grant, delegation chain, scope, expiration |
| Purpose | Declared purpose, policy basis, prohibited-purpose checks |
| Data | Sources, classifications, operations, derived sensitivity, material disclosures |
| Tools | Connectors and tools invoked, versions, requested and executed actions |
| Decision | Policy version, gate result, reason codes, risk tier |
| Oversight | Reviewer, evidence presented, time, authority, decision, rationale |
| Outcome | Requested action, executed action, affected systems or parties, downstream handoffs |
| Integrity | Receipt identifier, timestamps, canonicalization or integrity reference |
| Remedy | Human contact, review route, reversal or correction status, retention and expiry |

## 13. Implementation sequence

1. Discover service accounts, bots, API clients, agents, connectors, and workloads.
2. Classify each identity by owner, purpose, data, tools, actions, environment, and risk.
3. Eliminate shared and orphaned identities.
4. Separate service, instance, and human identities.
5. Replace broad standing access with bounded and expiring grants.
6. Establish policy decision and enforcement points.
7. Add pre-execution gating for consequential actions.
8. Implement disclosure, logging, Trust Receipt, monitoring, and revocation.
9. Run negative tests and close critical gaps.
10. Reassess after every material model, tool, provider, permission, or purpose change.

## 14. Standards alignment

| Source | Relevant contribution | NHIG-CP use |
| --- | --- | --- |
| NIST, Software and AI Agent Identity and Authorization Concept Paper, 2026 | Identification, authentication, authorization, delegation, auditing, data-flow provenance, prompt injection | Primary agent-identity problem framing |
| NIST SP 800-207, Zero Trust Architecture | No implicit trust; continuous evaluation; person and non-person entities | Core authorization and monitoring invariants |
| NIST SP 800-162, ABAC | Attribute-based authorization and independent credentials for non-person entities | Context-bound policy model |
| NIST SP 800-53 Rev. 5 | Account, access, credential, audit, incident, configuration, and supply-chain controls | Control evidence and organizational implementation |
| NIST AI RMF 1.0 | Govern, Map, Measure, and Manage | Enterprise AI risk lifecycle |
| NIST CSF 2.0 | Govern, Identify, Protect, Detect, Respond, and Recover | Cybersecurity operating model |
| RFC 9700, OAuth 2.0 Security BCP | Current OAuth threat model and security practices | Token and client security |
| RFC 8693, OAuth 2.0 Token Exchange | Delegation and impersonation token exchange | Bounded “on behalf of” authority |
| SPIFFE/SPIRE | Cryptographic workload identity and attestation | Workload and instance identity |
| SCIM 2.0 | Identity provisioning, update, and deprovisioning | Lifecycle management |
| ISO/IEC 42001:2023 | AI management-system requirements and continual improvement | Management-system integration |

## 15. Open research questions

1. Which identity attributes must remain persistent, and which should be regenerated for every task?
2. How should an agent represent intent without treating model-generated rationale as proof of actual intent?
3. How can a policy engine recalculate sensitivity when data sources are aggregated?
4. What evidence is sufficient to establish meaningful human oversight under workload pressure?
5. How should revocation propagate through long-running and multi-agent workflows?
6. What portion of a receipt should be user-facing, auditor-facing, or restricted for security?
7. How can organizations verify deletion from third-party connectors and downstream processors?
8. Which controls can be tested deterministically across different agent platforms?
9. How should identity and authority be preserved when an agent changes models or providers mid-task?
10. How should public-facing agents disclose operator, provider, data access, and human remedy without overwhelming users?

## 16. References

- National Institute of Standards and Technology. (2026). [Accelerating the Adoption of Software and AI Agent Identity and Authorization](https://www.nccoe.nist.gov/sites/default/files/2026-02/accelerating-the-adoption-of-software-and-ai-agent-identity-and-authorization-concept-paper.pdf).
- National Institute of Standards and Technology. (2026). [AI Agent Standards Initiative](https://www.nist.gov/artificial-intelligence/ai-agent-standards-initiative).
- Rose, S., Borchert, O., Mitchell, S., & Connelly, S. (2020). [NIST SP 800-207: Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.800-207).
- Hu, V. C., et al. (2014). [NIST SP 800-162: Guide to Attribute Based Access Control](https://doi.org/10.6028/NIST.SP.800-162).
- Joint Task Force. (2020). [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://doi.org/10.6028/NIST.SP.800-53r5).
- National Institute of Standards and Technology. (2023). [Artificial Intelligence Risk Management Framework 1.0](https://doi.org/10.6028/NIST.AI.100-1).
- National Institute of Standards and Technology. (2024). [Cybersecurity Framework 2.0](https://doi.org/10.6028/NIST.CSWP.29).
- Lodderstedt, T., Bradley, J., Labunets, A., & Fett, D. (2025). [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
- Jones, M., Nadalin, A., Campbell, B., Bradley, J., & Mortimore, C. (2020). [RFC 8693: OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693).
- IETF. (2015). [RFC 7644: System for Cross-domain Identity Management Protocol](https://www.rfc-editor.org/rfc/rfc7644).
- Cloud Native Computing Foundation. [SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/).
- International Organization for Standardization. (2023). [ISO/IEC 42001:2023](https://www.iso.org/standard/81230.html).

