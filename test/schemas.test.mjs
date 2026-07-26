import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { loadCases, loadInvalidFixtures } from "../tools/lib/cases.mjs";
import { classify, compileSchemas, validateRecord } from "../tools/lib/schemas.mjs";

const { validators, meta } = compileSchemas();

describe("schemas", () => {
  it("are valid JSON Schema 2020-12 documents", () => {
    for (const [kind, result] of Object.entries(meta)) {
      assert.equal(result.valid, true, `${kind}: ${result.errors.join("; ")}`);
    }
  });

  it("declare a stable $id", () => {
    for (const result of Object.values(meta)) {
      assert.match(result.$id, /^https:\/\/emotionalinfrastructure\.org\/schemas\/.+\.json$/);
    }
  });

  it("accept a provider organization carrying its review status", () => {
    // Regression guard. The v0.1 identity schema expressed provider as an
    // allOf over a closed "organization" definition plus the provider-only
    // fields, which no object could satisfy — every identity record was
    // unrepresentable. See docs/CHANGELOG.md.
    const [identityCase] = loadCases().filter((c) => c.identities.length > 0);
    const identity = identityCase.identities[0];

    assert.equal(validators.identity(identity), true);
    assert.ok("external" in identity.provider);
    assert.ok("trust_status" in identity.provider);
  });

  it("still reject an unknown field on the provider", () => {
    const identity = structuredClone(loadCases()[0].identities[0]);
    identity.provider.unexpected_field = "x";
    assert.equal(validators.identity(identity), false);
  });
});

describe("example records", () => {
  const cases = loadCases();

  it("include at least one case", () => {
    assert.ok(cases.length > 0);
  });

  for (const caseData of cases) {
    describe(caseData.name, () => {
      it("validates every record against its schema", () => {
        for (const { file, kind, record } of caseData.files) {
          const { valid, errors } = validateRecord(validators, kind, record);
          assert.equal(valid, true, `${file}: ${errors.join("; ")}`);
        }
      });

      it("classifies every record unambiguously", () => {
        for (const { file, record } of caseData.files) {
          assert.ok(classify(record), `${file} could not be classified`);
        }
      });

      it("declares an expected result", () => {
        const expected = caseData.manifest.expected?.result;
        assert.ok(
          expected === "conformant" || expected === "non_conformant",
          `unexpected expected.result: ${expected}`,
        );
      });

      it("resolves the receipt's actor and grant within the case", () => {
        assert.ok(
          caseData.identityById.has(caseData.receipt.actor.identity_id),
          "receipt names an actor identity the case does not include",
        );
        assert.ok(
          caseData.grantById.has(caseData.receipt.authority.grant_id),
          "receipt names a grant the case does not include",
        );
      });
    });
  }
});

describe("negative fixtures", () => {
  const fixtures = loadInvalidFixtures();

  it("are listed in the manifest", () => {
    assert.ok(fixtures.length > 0);
  });

  for (const fixture of fixtures) {
    it(`rejects ${fixture.name} — ${fixture.reason}`, () => {
      const { valid, errors } = validateRecord(validators, fixture.schema, fixture.record);
      assert.equal(valid, false, "fixture was accepted but must be rejected");
      assert.ok(
        errors.some((error) => error.includes(fixture.expect_error_contains)),
        `rejected for the wrong reason: ${errors.join("; ")}`,
      );
    });
  }
});
