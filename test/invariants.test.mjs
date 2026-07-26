import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { loadCase, loadCases } from "../tools/lib/cases.mjs";
import { checkCase } from "../tools/lib/invariants.mjs";

const violationsOf = (caseData) =>
  checkCase(caseData).filter((finding) => finding.severity === "violation");

const idsOf = (caseData) => new Set(violationsOf(caseData).map((finding) => finding.invariant));

/** Fresh copy of a case, so a mutation in one test cannot reach another. */
const base = (name) => loadCase(name);

/** Add a grant to a loaded case, keeping the id index in step. */
function addGrant(caseData, grant) {
  caseData.grants.push(grant);
  caseData.grantById.set(grant.grant_id, grant);
}

describe("declared case expectations", () => {
  for (const caseData of loadCases()) {
    const expected = caseData.manifest.expected;

    it(`${caseData.name} matches its declared outcome`, () => {
      const actual = idsOf(caseData);

      if (expected.result === "conformant") {
        assert.deepEqual(
          [...actual],
          [],
          `expected no violations, got: ${violationsOf(caseData)
            .map((f) => `${f.invariant} ${f.message}`)
            .join(" | ")}`,
        );
      } else {
        assert.deepEqual([...actual].sort(), [...expected.invariants].sort());
      }
    });
  }
});

describe("INV-01 no anonymous execution", () => {
  it("flags an instance id that repeats the service id", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.actor.instance_id = caseData.receipt.actor.identity_id;
    assert.ok(idsOf(caseData).has("INV-01"));
  });

  it("flags an unregistered actor", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.actor.identity_id = "nhi-not-registered-anywhere";
    assert.ok(idsOf(caseData).has("INV-01"));
  });

  it("flags execution by a revoked identity", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].lifecycle_status = "revoked";
    assert.ok(idsOf(caseData).has("INV-01"));
  });
});

describe("INV-02 no ambient authority", () => {
  it("flags an action the grant never named", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.requested_action.action_type = "delete";
    assert.ok(idsOf(caseData).has("INV-02"));
  });

  it("flags a grant issued to a different identity", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.grants[0].subject_identity_id = "nhi-some-other-agent-999";
    assert.ok(idsOf(caseData).has("INV-02"));
  });

  it("flags a decision made before the grant became valid", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.grants[0].not_before = "2026-07-25T23:00:00Z";
    assert.ok(idsOf(caseData).has("INV-02"));
  });

  it("accepts a decision inside the validity window", () => {
    assert.ok(!idsOf(base("RET-01-order-lookup")).has("INV-02"));
  });
});

describe("INV-03 no human credential inheritance", () => {
  it("flags a secret pasted in place of a store reference", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].credential_metadata[0].secret_reference = "sk-live-2f8a91c4d77b";
    assert.ok(idsOf(caseData).has("INV-03"));
  });

  it("accepts a scheme-qualified store reference", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].credential_metadata[0].secret_reference =
      "arn:aws:secretsmanager:us-east-1:123456789012:secret:agent";
    assert.ok(!idsOf(caseData).has("INV-03"));
  });

  it("flags a credential that expires before it is issued", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].credential_metadata[0].expires_at = "2026-07-25T13:00:00Z";
    assert.ok(idsOf(caseData).has("INV-03"));
  });
});

describe("INV-04 no privilege amplification", () => {
  it("flags a child grant that outlives its parent", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.grantById.get("grant-northstar-mail-20260725-0004").expires_at =
      "2026-07-26T13:00:00Z";
    assert.ok(idsOf(caseData).has("INV-04"));
  });

  it("flags a child grant of a parent that may not delegate", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.grantById.get("grant-northstar-productivity-20260725-0003").delegation.may_delegate =
      false;
    assert.ok(idsOf(caseData).has("INV-04"));
  });

  it("flags cross-tenant access the parent did not hold", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.grantById.get(
      "grant-northstar-mail-20260725-0004",
    ).constraints.cross_tenant_access_permitted = true;
    assert.ok(idsOf(caseData).has("INV-04"));
  });

  it("flags a region the parent did not allow", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.grantById.get("grant-northstar-mail-20260725-0004").constraints.allowed_regions = [
      "eu-west",
    ];
    assert.ok(idsOf(caseData).has("INV-04"));
  });

  it("accepts a strictly narrower child grant", () => {
    assert.ok(!idsOf(base("RET-08-vendor-email-delegation")).has("INV-04"));
  });
});

describe("INV-05 no invisible delegation", () => {
  it("detects a cycle in the delegation chain", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    const orchestratorGrant = caseData.grantById.get(
      "grant-northstar-productivity-20260725-0003",
    );
    const loopGrant = structuredClone(orchestratorGrant);
    loopGrant.grant_id = "grant-northstar-productivity-loop";
    loopGrant.delegation = { ...loopGrant.delegation, parent_grant_id: null };
    addGrant(caseData, loopGrant);

    caseData.receipt.authority.delegation_chain.push({
      sequence: 2,
      actor_id: "nhi-northstar-productivity-orchestrator-003",
      grant_id: "grant-northstar-productivity-loop",
      scope_narrowed: true,
    });
    caseData.receipt.actor.identity_id = "nhi-northstar-productivity-orchestrator-003";

    const messages = violationsOf(caseData)
      .filter((finding) => finding.invariant === "INV-05")
      .map((finding) => finding.message);
    assert.ok(messages.some((message) => message.includes("cycle")));
  });

  it("flags a hop that did not narrow scope", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.receipt.authority.delegation_chain[1].scope_narrowed = false;
    assert.ok(idsOf(caseData).has("INV-05"));
  });

  it("flags a chain that does not end at the acting identity", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.receipt.authority.delegation_chain[1].actor_id = "nhi-someone-else-000";
    assert.ok(idsOf(caseData).has("INV-05"));
  });

  it("flags a non-contiguous chain", () => {
    const caseData = base("RET-08-vendor-email-delegation");
    caseData.receipt.authority.delegation_chain[0].sequence = 3;
    caseData.receipt.authority.delegation_chain[1].sequence = 4;
    assert.ok(idsOf(caseData).has("INV-05"));
  });
});

describe("INV-06 no unreviewed high-consequence execution", () => {
  it("flags a reviewer without confirmed authority", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.human_oversight.reviewer.authority_confirmed = false;
    assert.ok(idsOf(caseData).has("INV-06"));
  });

  it("flags review recorded after execution began", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.human_oversight.reviewed_at = "2026-07-25T10:41:00Z";
    assert.ok(idsOf(caseData).has("INV-06"));
  });

  it("flags a rejected action that executed anyway", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.human_oversight.decision = "reject";
    assert.ok(idsOf(caseData).has("INV-06"));
  });

  it("flags an identity that approved its own action", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.human_oversight.reviewer.human_id = caseData.receipt.actor.identity_id;
    assert.ok(idsOf(caseData).has("INV-06"));
  });

  it("accepts review completed before execution by an authorised reviewer", () => {
    assert.ok(!idsOf(base("RET-02-loyalty-freeze")).has("INV-06"));
  });
});

describe("INV-07 no unlogged consequential action", () => {
  it("flags a record hash that is the wrong length for its algorithm", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.integrity.record_hash = "a".repeat(40);
    assert.ok(idsOf(caseData).has("INV-07"));
  });

  it("flags a placeholder signature", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.integrity.signature = "0".repeat(64);
    assert.ok(idsOf(caseData).has("INV-07"));
  });

  it("flags a consequential action with no human contact for remedy", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.remedy.human_contact_available = false;
    assert.ok(idsOf(caseData).has("INV-07"));
  });

  it("flags execution recorded before the gate decision", () => {
    const caseData = base("RET-02-loyalty-freeze");
    caseData.receipt.execution.started_at = "2026-07-25T10:00:00Z";
    assert.ok(idsOf(caseData).has("INV-07"));
  });
});

describe("INV-08 no indefinite identity", () => {
  it("flags an identity with no future review date", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].lifecycle.next_review_at =
      caseData.identities[0].lifecycle.last_reviewed_at;
    assert.ok(idsOf(caseData).has("INV-08"));
  });

  it("flags a grant that outlives its subject identity", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.identities[0].lifecycle.expires_at = "2026-07-25T15:00:00Z";
    assert.ok(idsOf(caseData).has("INV-08"));
  });

  it("flags a grant valid before it was issued", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.grants[0].not_before = "2026-07-24T00:00:00Z";
    assert.ok(idsOf(caseData).has("INV-08"));
  });
});

describe("INV-09 no silent scope expansion", () => {
  it("flags an unregistered tool", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.tools_and_connectors[0].tool_id = "shadow-export-tool";
    assert.ok(idsOf(caseData).has("INV-09"));
  });

  it("flags an operation outside the registered tool scope", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.tools_and_connectors[0].requested_operation = "delete_order";
    assert.ok(idsOf(caseData).has("INV-09"));
  });

  it("flags a data source outside the identity's scopes", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.data_access[0].source_id = "payroll/employees/e-1";
    assert.ok(idsOf(caseData).has("INV-09"));
  });

  it("flags data used despite a purpose mismatch", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.data_access[0].purpose_match = false;
    assert.ok(idsOf(caseData).has("INV-09"));
  });

  it("accepts elevated derived sensitivity when human review contained it", () => {
    // RET-02 aggregates transaction history, raising sensitivity, but the gate
    // routed it to a completed human review.
    assert.ok(!idsOf(base("RET-02-loyalty-freeze")).has("INV-09"));
  });
});

describe("INV-10 fail closed on critical uncertainty", () => {
  it("flags a denied action that executed", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.governance_decision.decision = "deny";
    assert.ok(idsOf(caseData).has("INV-10"));
  });

  it("flags a failed prohibited-purpose check that did not stop the action", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.purpose.prohibited_purpose_checks[0].result = "fail";
    assert.ok(idsOf(caseData).has("INV-10"));
  });

  it("flags an unresolved check treated as a pass", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.purpose.prohibited_purpose_checks[0].result = "unresolved";
    assert.ok(idsOf(caseData).has("INV-10"));
  });

  it("flags a completed execution with no executed action recorded", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.execution.executed_action = null;
    assert.ok(idsOf(caseData).has("INV-10"));
  });

  it("flags a blocked action that still recorded an executed action", () => {
    const caseData = base("RET-01-order-lookup");
    caseData.receipt.execution.status = "blocked";
    assert.ok(idsOf(caseData).has("INV-10"));
  });
});
