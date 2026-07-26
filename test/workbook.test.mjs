// Consistency between the workbook data and the control profile prose.
//
// The workbook and the profile are authored separately and can drift: a
// control renamed in one, a conformance class changed in the other, a test
// pointing at a control that no longer exists. These checks make that drift a
// build failure instead of a reader's problem.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, it } from "node:test";

import { readJson, REPO_ROOT } from "../tools/lib/schemas.mjs";

const DATA = join(REPO_ROOT, "workbook", "data");
const PROFILE = readFileSync(join(REPO_ROOT, "docs", "NHIG_Control_Profile_v0.1.md"), "utf8");

const controls = readJson(join(DATA, "controls.json"));
const risks = readJson(join(DATA, "risks.json"));
const tests = readJson(join(DATA, "conformance_tests.json"));
const standards = readJson(join(DATA, "standards_mapping.json"));
const retailCases = readJson(join(DATA, "retail_cases.json"));

const controlIds = new Set(controls.map((control) => control.control_id));

/**
 * Control identifiers named in a workbook cell.
 *
 * The workbook writes references three ways, and all three have to resolve:
 *   "NHIG-09; NHIG-12"        explicit
 *   "NHIG-01, 03, 17, 18"     abbreviated after the first entry
 *   "NHIG-01 through NHIG-21" an inclusive range
 */
function referencedControls(value) {
  const text = String(value);
  const range = text.match(/NHIG-(\d{2})\s+through\s+NHIG-(\d{2})/i);
  if (range) {
    const [from, to] = [Number(range[1]), Number(range[2])];
    return Array.from({ length: to - from + 1 }, (_, index) =>
      `NHIG-${String(from + index).padStart(2, "0")}`,
    );
  }
  // Every two-digit number in the cell is a control number: the identifiers
  // are the only numerics these columns carry.
  return [...text.matchAll(/\d{2}/g)].map((match) => `NHIG-${match[0]}`);
}

/** Control ids used as section headings in the profile: "### NHIG-07: ...". */
function profileControlHeadings() {
  const headings = new Map();
  for (const match of PROFILE.matchAll(/^### (NHIG-\d{2}): (.+)$/gm)) {
    headings.set(match[1], match[2].trim());
  }
  return headings;
}

/**
 * Control numbers listed on a "Required controls:" line in section 11.
 *
 * The profile abbreviates after the first entry — "NHIG-01, 02, 03, 05" — so
 * the numbers are read directly rather than the full identifiers.
 */
function profileClassMembership() {
  const lines = [...PROFILE.matchAll(/^Required controls: (.+)$/gm)].map((match) => match[1]);
  assert.equal(lines.length, 3, "expected three conformance classes in section 11");

  return lines.map((line) => {
    const numbers = [...line.matchAll(/\d{2}/g)].map((match) => `NHIG-${match[0]}`);
    return new Set(numbers);
  });
}

describe("workbook totals", () => {
  // The package overview states these totals; they are the headline claim a
  // reader checks first.
  const expected = { controls: 21, risks: 17, tests: 28, standards: 12, retailCases: 8 };

  it(`has ${expected.controls} controls`, () => assert.equal(controls.length, expected.controls));
  it(`has ${expected.risks} risks`, () => assert.equal(risks.length, expected.risks));
  it(`has ${expected.tests} conformance tests`, () => assert.equal(tests.length, expected.tests));
  it(`has ${expected.standards} mapped sources`, () =>
    assert.equal(standards.length, expected.standards));
  it(`has ${expected.retailCases} retail cases`, () =>
    assert.equal(retailCases.length, expected.retailCases));

  it("states those totals in the package overview", () => {
    const overview = readFileSync(
      join(REPO_ROOT, "docs", "NHIG_Package_Overview_v0.1.md"),
      "utf8",
    );
    for (const [label, count] of [
      [`${expected.controls} controls`, expected.controls],
      [`${expected.risks} risks`, expected.risks],
      [`${expected.tests} conformance tests`, expected.tests],
      [`${expected.retailCases} retail cases`, expected.retailCases],
    ]) {
      assert.ok(overview.includes(label), `overview does not state "${label}" (${count})`);
    }
  });
});

describe("controls", () => {
  it("use sequential NHIG identifiers with no gaps", () => {
    const numbers = controls.map((control) => Number(control.control_id.slice(5)));
    assert.deepEqual(
      numbers,
      Array.from({ length: controls.length }, (_, index) => index + 1),
    );
  });

  it("match the control profile's section headings, by id and title", () => {
    const headings = profileControlHeadings();
    assert.equal(headings.size, controls.length);

    for (const control of controls) {
      const title = headings.get(control.control_id);
      assert.ok(title, `${control.control_id} has no section in the control profile`);
      assert.equal(
        title.toLowerCase(),
        control.title.toLowerCase(),
        `${control.control_id} is titled differently in the profile and the workbook`,
      );
    }
  });

  it("assign every control a defined class and risk tier", () => {
    for (const control of controls) {
      assert.match(control.minimum_class, /^(I|II|III)$/, control.control_id);
      assert.match(control.default_risk_tier, /^R[0-4]$/, control.control_id);
    }
  });
});

describe("conformance classes", () => {
  it("match section 11 of the control profile", () => {
    const [classI, classIIAdded, classIIIAdded] = profileClassMembership();

    // The profile states each class as an increment on the one below it.
    const expected = {
      I: classI,
      II: new Set([...classI, ...classIIAdded]),
      III: new Set([...classI, ...classIIAdded, ...classIIIAdded]),
    };

    const fromWorkbook = (klass) =>
      new Set(controls.filter((control) => control.minimum_class === klass).map((c) => c.control_id));

    assert.deepEqual([...fromWorkbook("I")].sort(), [...classI].sort(), "Class I membership");
    assert.deepEqual(
      [...fromWorkbook("II")].sort(),
      [...classIIAdded].sort(),
      "controls first required at Class II",
    );
    assert.deepEqual(
      [...fromWorkbook("III")].sort(),
      [...classIIIAdded].sort(),
      "controls first required at Class III",
    );

    // Classes must nest: each one includes everything below it.
    assert.ok([...expected.I].every((id) => expected.II.has(id)));
    assert.ok([...expected.II].every((id) => expected.III.has(id)));
    assert.equal(expected.III.size, controls.length, "Class III must cover every control");
  });
});

describe("cross references", () => {
  it("point every conformance test at a control that exists", () => {
    for (const test of tests) {
      const referenced = referencedControls(test.control);
      assert.ok(referenced.length > 0, `${test.test_id} names no control`);
      for (const id of referenced) {
        assert.ok(controlIds.has(id), `${test.test_id} references unknown ${id}`);
      }
    }
  });

  it("point every risk's primary controls at controls that exist", () => {
    for (const risk of risks) {
      for (const id of referencedControls(risk.primary_controls)) {
        assert.ok(controlIds.has(id), `${risk.risk_id} references unknown ${id}`);
      }
    }
  });

  it("point every standards mapping at controls that exist", () => {
    for (const source of standards) {
      for (const id of referencedControls(source.relevant_controls)) {
        assert.ok(controlIds.has(id), `${source.source_id} references unknown ${id}`);
      }
    }
  });

  it("point every retail case at controls that exist", () => {
    for (const retailCase of retailCases) {
      for (const id of referencedControls(retailCase.required_controls)) {
        assert.ok(controlIds.has(id), `${retailCase.case_id} references unknown ${id}`);
      }
    }
  });

  it("cover every control by at least one conformance test", () => {
    const covered = new Set(tests.flatMap((test) => referencedControls(test.control)));
    const uncovered = [...controlIds].filter((id) => !covered.has(id));
    assert.deepEqual(uncovered, [], `controls with no conformance test: ${uncovered.join(", ")}`);
  });

  it("give every risk a residual score no higher than its inherent score", () => {
    for (const risk of risks) {
      const inherent = Number(risk.inherent_score);
      const residual = Number(risk.residual_score);
      assert.ok(Number.isFinite(inherent) && Number.isFinite(residual), risk.risk_id);
      assert.ok(
        residual <= inherent,
        `${risk.risk_id}: residual ${residual} exceeds inherent ${inherent}`,
      );
    }
  });
});

describe("threat model", () => {
  // The profile's section 9 table numbers threats T-01..T-17; the risk
  // register numbers the same threats RISK-01..RISK-17 with fuller wording.
  // The registers are only usable together if the numbering stays aligned.
  const profileThreats = [...PROFILE.matchAll(/^\| (T-\d{2}) \| ([^|]+)\|/gm)].map((match) => ({
    id: match[1],
    title: match[2].trim(),
  }));

  it("has one profile threat per risk register entry", () => {
    assert.equal(profileThreats.length, risks.length);
  });

  it("keeps risk and threat numbering aligned", () => {
    const threatIds = new Set(profileThreats.map((threat) => threat.id));
    for (const risk of risks) {
      const expected = risk.risk_id.replace(/^RISK-/, "T-");
      assert.ok(threatIds.has(expected), `${risk.risk_id} has no matching ${expected}`);
    }
  });
});
