#!/usr/bin/env node
// Governance conformance run over the example cases.
//
// Each case declares in its case.json what the harness should conclude:
//
//   "expected": { "result": "conformant" }
//   "expected": { "result": "non_conformant", "invariants": ["INV-04"] }
//
// A conformant case must produce no violations. A non-conformant case must
// produce a violation for every invariant it names, and none that it does not
// — so a check that starts over-reporting is caught as loudly as one that
// stops reporting.
//
//   node tools/conformance.mjs [case-name ...]

import { loadCases } from "./lib/cases.mjs";
import { checkCase } from "./lib/invariants.mjs";
import { bold, detail, dim, FAIL, heading, line, PASS, summary, WARN } from "./lib/report.mjs";

function evaluate(caseData) {
  const findings = checkCase(caseData);
  const violations = findings.filter((finding) => finding.severity === "violation");
  const advisories = findings.filter((finding) => finding.severity === "advisory");

  const expected = caseData.manifest.expected ?? {};
  const expectedInvariants = new Set(expected.invariants ?? []);
  const actualInvariants = new Set(violations.map((finding) => finding.invariant));

  const problems = [];

  if (expected.result === "conformant") {
    if (violations.length > 0) {
      problems.push("expected a conformant case but found violations");
    }
  } else if (expected.result === "non_conformant") {
    if (expectedInvariants.size === 0) {
      problems.push("non-conformant cases must name the invariants they violate");
    }
    for (const id of expectedInvariants) {
      if (!actualInvariants.has(id)) {
        problems.push(`expected a ${id} violation, none reported`);
      }
    }
    for (const id of actualInvariants) {
      if (!expectedInvariants.has(id)) {
        problems.push(`reported an unexpected ${id} violation`);
      }
    }
  } else {
    problems.push(`case.json has no recognised expected.result (got ${expected.result})`);
  }

  return { findings, violations, advisories, problems };
}

function main(argv) {
  const selected = new Set(argv);
  const cases = loadCases().filter((caseData) => selected.size === 0 || selected.has(caseData.name));

  heading("Governance invariants over example cases");
  let failures = 0;

  if (cases.length === 0) {
    line(FAIL, "examples/cases", "no cases selected");
    return summary("Conformance", 1);
  }

  for (const caseData of cases) {
    const { violations, advisories, problems } = evaluate(caseData);
    const title = caseData.manifest.title ?? caseData.name;
    const note = [
      caseData.manifest.workbook_case,
      `${violations.length} violation${violations.length === 1 ? "" : "s"}`,
    ]
      .filter(Boolean)
      .join(" · ");

    if (problems.length === 0) {
      line(PASS, title, note);
    } else {
      failures += 1;
      line(FAIL, title, note);
      problems.forEach((problem) => detail(`! ${problem}`));
    }

    // Violations are printed whether or not the case passes: for an expected
    // failure they are the evidence the case exists to produce.
    for (const finding of violations) {
      detail(`${finding.invariant} [${finding.controls.join(", ")}] ${finding.message}`);
    }
    for (const finding of advisories) {
      detail(`${finding.invariant} advisory: ${finding.message}`);
    }
  }

  const advisoryTotal = cases.reduce(
    (total, caseData) => total + evaluate(caseData).advisories.length,
    0,
  );
  if (advisoryTotal > 0) {
    console.log("");
    line(WARN, `${advisoryTotal} advisory finding(s)`, "SHOULD-level, not failures");
  }

  console.log(dim(`\n${bold(String(cases.length))} case(s) evaluated`));
  return summary("Conformance", failures);
}

process.exit(main(process.argv.slice(2)));
