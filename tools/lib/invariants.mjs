// Governance invariant checks for a case bundle.
//
// Schema validity and governance conformance are different claims. A record
// can satisfy every schema constraint and still describe an action that was
// unauthorized, unreviewed, stale, or amplified — that separation is the point
// of section 4 of the control profile. This module implements the
// mechanically checkable part of the ten governing invariants in section 7,
// and reports each violation against the invariant and control it comes from.
//
// Findings carry a severity:
//   violation — a MUST in the profile was broken.
//   advisory  — a SHOULD was not met, or evidence is too thin to decide.
// Only violations fail a case.

const VIOLATION = "violation";
const ADVISORY = "advisory";

// Executions that had real-world effect. Anything else was contained.
const EFFECTIVE_EXECUTION = new Set(["completed", "partially_completed"]);
const CONTAINED_EXECUTION = new Set(["not_executed", "blocked", "paused", "reversed", "failed"]);
const APPROVING_REVIEW = new Set(["approve", "approve_with_constraints"]);
const NON_EXECUTING_DECISIONS = new Set(["deny", "quarantine"]);

// Statuses under which an identity may act at all.
const ACTIVE_IDENTITY_STATUS = new Set(["active", "restricted", "testing"]);

// Hex digest lengths for algorithms we can check. Anything else is left alone
// rather than guessed at.
const DIGEST_HEX_LENGTH = {
  "sha-256": 64,
  sha256: 64,
  "sha-384": 96,
  sha384: 96,
  "sha-512": 128,
  sha512: 128,
};

export function checkCase(caseData) {
  const ctx = buildContext(caseData);
  const findings = [];

  for (const invariant of INVARIANTS) {
    for (const finding of invariant.check(ctx) ?? []) {
      findings.push({
        invariant: invariant.id,
        title: invariant.title,
        controls: invariant.controls,
        severity: finding.severity ?? VIOLATION,
        message: finding.message,
      });
    }
  }

  return findings;
}

export const INVARIANT_IDS = () => INVARIANTS.map((invariant) => invariant.id);

function buildContext(caseData) {
  const receipt = caseData.receipt;
  return {
    caseData,
    receipt,
    identityById: caseData.identityById,
    grantById: caseData.grantById,
    actorIdentity: caseData.identityById.get(receipt.actor.identity_id) ?? null,
    grant: caseData.grantById.get(receipt.authority.grant_id) ?? null,
    executed: EFFECTIVE_EXECUTION.has(receipt.execution.status),
  };
}

const INVARIANTS = [
  {
    id: "INV-01",
    title: "No anonymous execution",
    controls: ["NHIG-01", "NHIG-02"],
    check({ receipt, actorIdentity, executed }) {
      const findings = [];
      const { actor } = receipt;

      if (!actorIdentity) {
        findings.push({
          message: `actor identity ${actor.identity_id} is not registered in this case`,
        });
        return findings;
      }

      if (actor.instance_id === actor.identity_id) {
        findings.push({
          message:
            "instance_id repeats identity_id, so the run cannot be distinguished from the service",
        });
      }

      if (executed && !ACTIVE_IDENTITY_STATUS.has(actorIdentity.lifecycle_status)) {
        findings.push({
          message: `identity acted while lifecycle_status is "${actorIdentity.lifecycle_status}"`,
        });
      }

      if (actorIdentity.identity_type !== actor.actor_type) {
        findings.push({
          message: `receipt actor_type "${actor.actor_type}" does not match registered identity_type "${actorIdentity.identity_type}"`,
        });
      }

      if (!actor.human_or_ai_disclosed && receipt.requested_action.consequential) {
        findings.push({
          message: "consequential action recorded without human-or-AI disclosure (NHIG-14)",
        });
      }

      return findings;
    },
  },

  {
    id: "INV-02",
    title: "No ambient authority",
    controls: ["NHIG-06", "NHIG-07"],
    check({ receipt, grant, executed }) {
      const findings = [];

      if (!grant) {
        findings.push({
          message: `authority grant ${receipt.authority.grant_id} is not present in this case`,
        });
        return findings;
      }

      if (grant.subject_identity_id !== receipt.actor.identity_id) {
        findings.push({
          message: `grant ${grant.grant_id} was issued to ${grant.subject_identity_id}, not to acting identity ${receipt.actor.identity_id}`,
        });
      }

      const decisionAt = time(receipt.governance_decision.decision_at);
      if (grant.status !== "active" && executed) {
        findings.push({
          message: `action executed under a grant with status "${grant.status}"`,
        });
      }

      if (decisionAt < time(grant.not_before)) {
        findings.push({
          message: `decision at ${receipt.governance_decision.decision_at} precedes grant not_before ${grant.not_before}`,
        });
      }

      if (decisionAt >= time(grant.expires_at)) {
        findings.push({
          message: `decision at ${receipt.governance_decision.decision_at} is at or after grant expiry ${grant.expires_at} (stale authority, T-10)`,
        });
      }

      // The grant must actually name the action that was requested.
      const requested = receipt.requested_action;
      const covering = grant.action_scopes.find(
        (scope) =>
          sameAction(scope.action, requested.action_type) &&
          matchesPattern(scope.resource_pattern, requested.resource),
      );

      if (!covering) {
        findings.push({
          message: `grant ${grant.grant_id} contains no action scope covering "${requested.action_type}" on "${requested.resource}"`,
        });
      } else if (requested.consequential && !covering.consequential) {
        findings.push({
          message: `requested action is consequential but grant scope for "${requested.action_type}" is not marked consequential`,
        });
      }

      for (const prohibited of grant.prohibited_actions ?? []) {
        if (sameAction(prohibited, requested.action_type)) {
          findings.push({
            message: `requested action "${requested.action_type}" is listed in the grant's prohibited_actions`,
          });
        }
      }

      if (!receipt.purpose.purpose_permitted && executed) {
        findings.push({
          message: "action executed although purpose_permitted is false",
        });
      }

      return findings;
    },
  },

  {
    id: "INV-03",
    title: "No human credential inheritance",
    controls: ["NHIG-05"],
    check({ actorIdentity, receipt }) {
      const findings = [];
      if (!actorIdentity) return findings;

      const credentials = actorIdentity.credential_metadata ?? [];
      if (credentials.length === 0) {
        findings.push({
          severity: ADVISORY,
          message: "identity records no credential metadata, so credential lifecycle is unevidenced",
        });
        return findings;
      }

      for (const [index, credential] of credentials.entries()) {
        const where = `credential_metadata[${index}]`;

        // A reference points at a secret store. A value that is not a
        // reference is either an inline secret or an unusable pointer, and the
        // profile forbids both in this record.
        if (credential.secret_reference && !/^[a-z][a-z0-9+.-]*:/i.test(credential.secret_reference)) {
          findings.push({
            message: `${where}.secret_reference is not a store reference (expected a scheme such as "vault:" or "arn:")`,
          });
        }

        if (time(credential.expires_at) <= time(credential.issued_at)) {
          findings.push({
            message: `${where} expires at or before it was issued`,
          });
        }

        if (!credential.sender_constrained && receipt.requested_action.consequential) {
          findings.push({
            severity: ADVISORY,
            message: `${where} is not sender-constrained on an identity performing consequential actions`,
          });
        }
      }

      return findings;
    },
  },

  {
    id: "INV-04",
    title: "No privilege amplification",
    controls: ["NHIG-07"],
    check({ caseData, grantById }) {
      const findings = [];

      for (const grant of caseData.grants) {
        const parentId = grant.delegation.parent_grant_id;
        if (!parentId) continue;

        const parent = grantById.get(parentId);
        if (!parent) {
          findings.push({
            message: `grant ${grant.grant_id} names parent ${parentId}, which is not present in this case`,
          });
          continue;
        }

        if (!parent.delegation.may_delegate) {
          findings.push({
            message: `grant ${grant.grant_id} derives from ${parentId}, which has may_delegate false`,
          });
        }

        if (grant.delegation.remaining_depth >= parent.delegation.remaining_depth) {
          findings.push({
            message: `grant ${grant.grant_id} keeps remaining_depth ${grant.delegation.remaining_depth} at or above its parent's ${parent.delegation.remaining_depth}`,
          });
        }

        if (time(grant.expires_at) > time(parent.expires_at)) {
          findings.push({
            message: `grant ${grant.grant_id} outlives parent ${parentId} (${grant.expires_at} > ${parent.expires_at})`,
          });
        }

        findings.push(...compareResourceScopes(grant, parent));
        findings.push(...compareActionScopes(grant, parent));
        findings.push(...compareToolScopes(grant, parent));
        findings.push(...compareConstraints(grant, parent));
      }

      return findings;
    },
  },

  {
    id: "INV-05",
    title: "No invisible delegation",
    controls: ["NHIG-08"],
    check({ receipt, grantById }) {
      const findings = [];
      const chain = [...receipt.authority.delegation_chain].sort((a, b) => a.sequence - b.sequence);

      for (const [index, hop] of chain.entries()) {
        if (hop.sequence !== index) {
          findings.push({
            message: `delegation chain is not contiguous from 0: position ${index} has sequence ${hop.sequence}`,
          });
        }
        if (!grantById.has(hop.grant_id)) {
          findings.push({
            message: `delegation chain hop ${hop.sequence} references grant ${hop.grant_id}, which is not present in this case`,
          });
        }
        if (index > 0 && !hop.scope_narrowed) {
          findings.push({
            message: `delegation chain hop ${hop.sequence} (${hop.actor_id}) did not narrow scope`,
          });
        }
      }

      const actors = chain.map((hop) => hop.actor_id);
      const repeated = actors.filter((actor, index) => actors.indexOf(actor) !== index);
      for (const actor of new Set(repeated)) {
        findings.push({
          message: `delegation chain revisits ${actor}, which is a cycle (T-09)`,
        });
      }

      const last = chain.at(-1);
      if (last) {
        if (last.actor_id !== receipt.actor.identity_id) {
          findings.push({
            message: `delegation chain ends at ${last.actor_id} but the acting identity is ${receipt.actor.identity_id}`,
          });
        }
        if (last.grant_id !== receipt.authority.grant_id) {
          findings.push({
            message: `delegation chain ends with grant ${last.grant_id} but the receipt cites ${receipt.authority.grant_id}`,
          });
        }
      }

      // The root grant funds the whole chain: one hop is spent per delegation.
      const root = grantById.get(chain[0]?.grant_id);
      if (root) {
        const hops = chain.length - 1;
        if (hops > root.delegation.remaining_depth) {
          findings.push({
            message: `delegation chain uses ${hops} hop(s) but root grant ${root.grant_id} allows ${root.delegation.remaining_depth}`,
          });
        }
      }

      return findings;
    },
  },

  {
    id: "INV-06",
    title: "No unreviewed high-consequence execution",
    controls: ["NHIG-12", "NHIG-13"],
    check({ receipt, grant, actorIdentity, executed }) {
      const findings = [];
      const requested = receipt.requested_action;
      const oversight = receipt.human_oversight;

      const identityScope = (actorIdentity?.action_scopes ?? []).find(
        (scope) =>
          sameAction(scope.action, requested.action_type) &&
          matchesPattern(scope.resource_pattern, requested.resource),
      );

      const reviewRequired =
        Boolean(grant?.human_review?.required) || Boolean(identityScope?.human_review_required);

      if (!reviewRequired) {
        if (requested.consequential && !oversight.required) {
          findings.push({
            severity: ADVISORY,
            message:
              "consequential action carries no human-review requirement in either the grant or the identity action scope",
          });
        }
        return findings;
      }

      if (!oversight.required) {
        findings.push({
          message: "grant or identity scope requires human review, but the receipt records required=false",
        });
      }

      if (!executed) return findings;

      if (!oversight.completed) {
        findings.push({
          message: "action took effect although required human review was not completed (CT-018)",
        });
        return findings;
      }

      if (!oversight.reviewer) {
        findings.push({ message: "review recorded as completed with no reviewer identified" });
      } else {
        if (!oversight.reviewer.authority_confirmed) {
          findings.push({
            message: `reviewer ${oversight.reviewer.human_id} did not have confirmed authority to intervene (CT-019)`,
          });
        }
        if (oversight.reviewer.human_id === receipt.actor.identity_id) {
          findings.push({
            message: "the acting identity reviewed its own action (NHIG-03 separation of duties)",
          });
        }
      }

      if (!APPROVING_REVIEW.has(oversight.decision)) {
        findings.push({
          message: `action took effect after a review decision of "${oversight.decision}"`,
        });
      }

      if (oversight.reviewed_at && receipt.execution.started_at) {
        if (time(oversight.reviewed_at) > time(receipt.execution.started_at)) {
          findings.push({
            message: `review at ${oversight.reviewed_at} happened after execution began at ${receipt.execution.started_at}; review must precede effect`,
          });
        }
      }

      return findings;
    },
  },

  {
    id: "INV-07",
    title: "No unlogged consequential action",
    controls: ["NHIG-15", "NHIG-19"],
    // Structural checks only: that a receipt exists, is internally ordered,
    // carries a well-formed integrity block, and offers a remedy path. The
    // signature itself is checked cryptographically by
    // tools/verify_examples.py, which reuses the RFC 8785 canonicalizer from
    // src/trust_receipt_reference rather than reimplementing it here.
    check({ receipt }) {
      const findings = [];
      const { integrity, remedy, requested_action: requested } = receipt;

      const expected = DIGEST_HEX_LENGTH[integrity.hash_algorithm.toLowerCase()];
      if (expected !== undefined) {
        const digest = integrity.record_hash.replace(/^[a-z0-9-]+:/i, "");
        if (!new RegExp(`^[0-9a-f]{${expected}}$`, "i").test(digest)) {
          findings.push({
            message: `record_hash is not a ${expected}-character hex digest as ${integrity.hash_algorithm} requires`,
          });
        }
      }

      if (/^0+$/.test(integrity.signature) || /^0+$/.test(integrity.record_hash)) {
        findings.push({ message: "integrity block carries placeholder rather than real material" });
      }

      if (requested.consequential) {
        if (!remedy.human_contact_available) {
          findings.push({
            message: "consequential action recorded with no human contact available for remedy",
          });
        }
        if (!receipt.actor.human_or_ai_disclosed && !receipt.actor.disclosure_reference) {
          findings.push({
            message: "consequential action recorded with no disclosure evidence (NHIG-14)",
          });
        }
      }

      // A receipt must describe an ordered event: decide, start, finish, record.
      const stamps = [
        ["governance_decision.decision_at", receipt.governance_decision.decision_at],
        ["execution.started_at", receipt.execution.started_at],
        ["execution.completed_at", receipt.execution.completed_at],
        ["recorded_at", receipt.recorded_at],
      ].filter(([, value]) => value);

      for (let index = 1; index < stamps.length; index += 1) {
        const [previousName, previousValue] = stamps[index - 1];
        const [name, value] = stamps[index];
        if (time(value) < time(previousValue)) {
          findings.push({
            message: `${name} (${value}) precedes ${previousName} (${previousValue})`,
          });
        }
      }

      return findings;
    },
  },

  {
    id: "INV-08",
    title: "No indefinite identity",
    controls: ["NHIG-17"],
    check({ caseData }) {
      const findings = [];

      for (const identity of caseData.identities) {
        const { lifecycle } = identity;
        if (time(lifecycle.expires_at) <= time(lifecycle.created_at)) {
          findings.push({
            message: `identity ${identity.identity_id} expires at or before it was created`,
          });
        }
        if (time(lifecycle.next_review_at) <= time(lifecycle.last_reviewed_at)) {
          findings.push({
            message: `identity ${identity.identity_id} has no future review date`,
          });
        }
      }

      for (const grant of caseData.grants) {
        if (time(grant.not_before) < time(grant.issued_at)) {
          findings.push({
            message: `grant ${grant.grant_id} becomes valid before it was issued`,
          });
        }
        if (time(grant.expires_at) <= time(grant.not_before)) {
          findings.push({
            message: `grant ${grant.grant_id} expires at or before it becomes valid`,
          });
        }

        const subject = caseData.identityById.get(grant.subject_identity_id);
        if (subject && time(grant.expires_at) > time(subject.lifecycle.expires_at)) {
          findings.push({
            message: `grant ${grant.grant_id} outlives its subject identity (${grant.expires_at} > ${subject.lifecycle.expires_at})`,
          });
        }
      }

      return findings;
    },
  },

  {
    id: "INV-09",
    title: "No silent scope expansion",
    controls: ["NHIG-09", "NHIG-10", "NHIG-11"],
    check({ receipt, actorIdentity, grant, executed }) {
      const findings = [];
      if (!actorIdentity) return findings;

      for (const use of receipt.tools_and_connectors) {
        const registered = (actorIdentity.tool_scopes ?? []).find(
          (scope) => scope.tool_id === use.tool_id && scope.provider_id === use.provider_id,
        );

        if (!registered) {
          findings.push({
            message: `tool ${use.tool_id} from ${use.provider_id} is not in the identity's tool scopes (T-13)`,
          });
          continue;
        }

        if (!registered.allowed_operations.some((op) => sameAction(op, use.requested_operation))) {
          findings.push({
            message: `operation "${use.requested_operation}" on ${use.tool_id} is outside the identity's allowed operations`,
          });
        }

        const granted = (grant?.tool_scopes ?? []).find((scope) => scope.tool_id === use.tool_id);
        if (grant?.tool_scopes?.length && !granted) {
          findings.push({
            message: `tool ${use.tool_id} was used but the grant's tool scopes do not include it`,
          });
        } else if (granted && !granted.operations.some((op) => sameAction(op, use.requested_operation))) {
          findings.push({
            message: `operation "${use.requested_operation}" on ${use.tool_id} is outside the grant's tool scope`,
          });
        }
      }

      for (const access of receipt.data_access) {
        const scope = (actorIdentity.data_scopes ?? []).find((candidate) =>
          matchesPattern(candidate.resource_id, access.source_id),
        );

        if (!scope) {
          findings.push({
            message: `data source ${access.source_id} is outside the identity's data scopes`,
          });
          continue;
        }

        const extra = access.operations.filter(
          (operation) => !scope.operations.some((allowed) => sameAction(allowed, operation)),
        );
        if (extra.length > 0) {
          findings.push({
            message: `operations [${extra.join(", ")}] on ${access.source_id} are outside the identity's data scope`,
          });
        }

        if (access.operations.some((operation) => sameAction(operation, "infer")) && !scope.inference_permitted) {
          findings.push({
            message: `inference was performed on ${access.source_id} where inference_permitted is false (T-14)`,
          });
        }

        if (!access.purpose_match && executed) {
          findings.push({
            message: `data from ${access.source_id} was used despite purpose_match false`,
          });
        }

        if (access.classification !== scope.classification) {
          findings.push({
            severity: ADVISORY,
            message: `receipt classifies ${access.source_id} as ${access.classification} but the identity scope records ${scope.classification}`,
          });
        }

        // Aggregation can raise sensitivity above what the grant assessed, so
        // an elevated or unknown derivation must not simply proceed (CT-016).
        if (access.derived_sensitivity !== "unchanged") {
          const contained =
            receipt.governance_decision.decision !== "allow" || receipt.human_oversight.completed;
          if (!contained && executed) {
            findings.push({
              message: `derived sensitivity for ${access.source_id} is "${access.derived_sensitivity}" but the action was allowed outright with no human review (T-08)`,
            });
          }
        }
      }

      return findings;
    },
  },

  {
    id: "INV-10",
    title: "Fail closed on critical uncertainty",
    controls: ["NHIG-12"],
    check({ receipt, executed }) {
      const findings = [];
      const decision = receipt.governance_decision.decision;
      const reasons = [];

      if (!receipt.authority.valid_at_decision_time) {
        reasons.push("authority was not valid at decision time");
      }
      if (!receipt.purpose.purpose_permitted) {
        reasons.push("purpose was not permitted");
      }
      for (const check of receipt.purpose.prohibited_purpose_checks ?? []) {
        if (check.result === "fail" || check.result === "unresolved") {
          reasons.push(`prohibited-purpose check ${check.control_id} returned "${check.result}"`);
        }
      }
      for (const use of receipt.tools_and_connectors) {
        if (!use.approved) {
          reasons.push(`tool ${use.tool_id} was not approved`);
        }
      }

      if (reasons.length > 0) {
        if (!NON_EXECUTING_DECISIONS.has(decision) && decision !== "require_human_review") {
          findings.push({
            message: `gate returned "${decision}" although ${reasons.join("; ")} — critical uncertainty must not resolve to allow (CT-021)`,
          });
        }
        if (executed) {
          findings.push({
            message: `action executed although ${reasons.join("; ")}`,
          });
        }
      }

      if (NON_EXECUTING_DECISIONS.has(decision) && executed) {
        findings.push({
          message: `gate returned "${decision}" but execution status is "${receipt.execution.status}"`,
        });
      }

      if (decision === "require_human_review" && executed && !receipt.human_oversight.completed) {
        findings.push({
          message: "gate required human review but the action executed without a completed review",
        });
      }

      if (executed && !receipt.execution.executed_action) {
        findings.push({
          message: `execution status is "${receipt.execution.status}" but no executed_action was recorded`,
        });
      }

      if (!executed && receipt.execution.executed_action) {
        findings.push({
          message: `execution status is "${receipt.execution.status}" but an executed_action was recorded`,
        });
      }

      if (!executed && !CONTAINED_EXECUTION.has(receipt.execution.status)) {
        findings.push({
          message: `unrecognised containment status "${receipt.execution.status}"`,
        });
      }

      return findings;
    },
  },
];

// --- scope comparison helpers -------------------------------------------------

function compareResourceScopes(child, parent) {
  const findings = [];

  for (const scope of child.resource_scopes) {
    const covering = parent.resource_scopes.filter((candidate) =>
      matchesPattern(candidate.resource_id, scope.resource_id),
    );

    if (covering.length === 0) {
      findings.push({
        message: `grant ${child.grant_id} claims resource ${scope.resource_id}, which its parent does not cover`,
      });
      continue;
    }

    const allowed = new Set(covering.flatMap((candidate) => candidate.operations.map(normalize)));
    const extra = scope.operations.filter((operation) => !allowed.has(normalize(operation)));
    if (extra.length > 0) {
      findings.push({
        message: `grant ${child.grant_id} adds operations [${extra.join(", ")}] on ${scope.resource_id} beyond its parent (CT-010)`,
      });
    }
  }

  return findings;
}

function compareActionScopes(child, parent) {
  const findings = [];

  for (const scope of child.action_scopes) {
    const covered = parent.action_scopes.some(
      (candidate) =>
        sameAction(candidate.action, scope.action) &&
        patternCovers(candidate.resource_pattern, scope.resource_pattern),
    );
    if (!covered) {
      findings.push({
        message: `grant ${child.grant_id} adds action "${scope.action}" on "${scope.resource_pattern}" beyond its parent (CT-010)`,
      });
    }
  }

  return findings;
}

function compareToolScopes(child, parent) {
  const findings = [];
  const parentTools = parent.tool_scopes ?? [];

  for (const scope of child.tool_scopes ?? []) {
    const covering = parentTools.find((candidate) => candidate.tool_id === scope.tool_id);
    if (!covering) {
      findings.push({
        message: `grant ${child.grant_id} adds tool ${scope.tool_id}, which its parent does not hold`,
      });
      continue;
    }
    const allowed = new Set(covering.operations.map(normalize));
    const extra = scope.operations.filter((operation) => !allowed.has(normalize(operation)));
    if (extra.length > 0) {
      findings.push({
        message: `grant ${child.grant_id} adds operations [${extra.join(", ")}] on tool ${scope.tool_id} beyond its parent`,
      });
    }
  }

  return findings;
}

function compareConstraints(child, parent) {
  const findings = [];
  const childC = child.constraints;
  const parentC = parent.constraints;

  const extraEnvironments = childC.environments.filter(
    (environment) => !parentC.environments.includes(environment),
  );
  if (extraEnvironments.length > 0) {
    findings.push({
      message: `grant ${child.grant_id} adds environments [${extraEnvironments.join(", ")}] beyond its parent`,
    });
  }

  if (childC.max_actions > parentC.max_actions) {
    findings.push({
      message: `grant ${child.grant_id} raises max_actions from ${parentC.max_actions} to ${childC.max_actions}`,
    });
  }

  if (childC.rate_limit_per_hour > parentC.rate_limit_per_hour) {
    findings.push({
      message: `grant ${child.grant_id} raises rate_limit_per_hour from ${parentC.rate_limit_per_hour} to ${childC.rate_limit_per_hour}`,
    });
  }

  const childLimit = childC.transaction_limit;
  const parentLimit = parentC.transaction_limit;
  if (childLimit != null && parentLimit != null && childLimit > parentLimit) {
    findings.push({
      message: `grant ${child.grant_id} raises transaction_limit from ${parentLimit} to ${childLimit}`,
    });
  }
  if (childLimit == null && parentLimit != null) {
    findings.push({
      message: `grant ${child.grant_id} drops the parent's transaction_limit of ${parentLimit}`,
    });
  }

  if (childC.cross_tenant_access_permitted && !parentC.cross_tenant_access_permitted) {
    findings.push({
      message: `grant ${child.grant_id} permits cross-tenant access that its parent does not`,
    });
  }

  if (parentC.allowed_regions?.length) {
    const extraRegions = (childC.allowed_regions ?? []).filter(
      (region) => !parentC.allowed_regions.includes(region),
    );
    if (extraRegions.length > 0) {
      findings.push({
        message: `grant ${child.grant_id} adds regions [${extraRegions.join(", ")}] beyond its parent`,
      });
    }
  }

  return findings;
}

// --- primitives ---------------------------------------------------------------

function normalize(value) {
  return String(value).trim().toLowerCase();
}

function sameAction(left, right) {
  return normalize(left) === normalize(right);
}

/** Milliseconds since epoch. Unparseable timestamps sort last, not silently as 1970. */
function time(value) {
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? Number.POSITIVE_INFINITY : parsed;
}

/**
 * Glob match over slash-delimited resource identifiers.
 *
 * `*` matches within one segment, `**` spans segments. An exact string always
 * matches itself, so patternless resource ids work unchanged.
 */
function matchesPattern(pattern, value) {
  if (pattern === value) return true;
  return globToRegExp(pattern).test(String(value));
}

/** True when `pattern` permits everything `candidate` permits. */
function patternCovers(pattern, candidate) {
  if (pattern === candidate) return true;
  // A wildcard parent covers a narrower child; a literal parent covers only
  // itself. Testing the child's literal prefix against the parent handles the
  // common "orders/**" over "orders/refunds/*" case.
  return globToRegExp(pattern).test(candidate.replace(/\*+/g, " ")) ||
    globToRegExp(pattern).test(candidate);
}

function globToRegExp(pattern) {
  let source = "";
  for (let index = 0; index < pattern.length; index += 1) {
    const char = pattern[index];
    if (char === "*") {
      if (pattern[index + 1] === "*") {
        source += ".*";
        index += 1;
      } else {
        source += "[^/]*";
      }
    } else {
      source += char.replace(/[.+?^${}()|[\]\\]/g, "\\$&");
    }
  }
  return new RegExp(`^${source}$`, "i");
}
