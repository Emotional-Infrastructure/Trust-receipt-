#!/usr/bin/env node
// Schema validation for the NHIG package.
//
// Three passes:
//   1. Each schema is checked against the JSON Schema 2020-12 meta-schema.
//   2. Every record in every example case is checked against its schema.
//   3. Every fixture in examples/invalid/ must be rejected, for the reason its
//      manifest entry claims — a schema that accepts bad records is worth
//      nothing, and workbook test CT-022 asks for exactly this evidence.
//
//   node tools/validate.mjs

import { relative } from "node:path";

import { loadCases, loadInvalidFixtures } from "./lib/cases.mjs";
import { compileSchemas, REPO_ROOT, schemaFileNames, SCHEMA_FILES, validateRecord } from "./lib/schemas.mjs";
import { detail, FAIL, heading, line, PASS, summary } from "./lib/report.mjs";

function checkMetaSchemas(meta) {
  heading("Schemas against JSON Schema 2020-12");
  let failures = 0;

  const known = new Set(Object.values(SCHEMA_FILES));
  for (const file of schemaFileNames()) {
    if (!known.has(file)) {
      line(FAIL, file, "not registered in SCHEMA_FILES");
      failures += 1;
    }
  }

  for (const [kind, result] of Object.entries(meta)) {
    if (result.valid) {
      line(PASS, SCHEMA_FILES[kind], result.$id);
    } else {
      failures += 1;
      line(FAIL, SCHEMA_FILES[kind]);
      result.errors.forEach(detail);
    }
  }

  return failures;
}

function checkCaseRecords(validators, cases) {
  heading("Example records against their schemas");
  let failures = 0;

  for (const caseData of cases) {
    for (const { file, kind, record } of caseData.files) {
      const where = `${caseData.name}/${file}`;
      const { valid, errors } = validateRecord(validators, kind, record);
      if (valid) {
        line(PASS, where, kind);
      } else {
        failures += 1;
        line(FAIL, where, kind);
        errors.forEach(detail);
      }
    }
  }

  if (cases.length === 0) {
    line(FAIL, "examples/cases", "no cases found");
    failures += 1;
  }

  return failures;
}

function checkInvalidFixtures(validators, fixtures) {
  heading("Negative fixtures must be rejected");
  let failures = 0;

  for (const fixture of fixtures) {
    const where = relative(REPO_ROOT, fixture.file) || fixture.file;
    const { valid, errors } = validateRecord(validators, fixture.schema, fixture.record);

    if (valid) {
      failures += 1;
      line(FAIL, where, "accepted a record that must be rejected");
      continue;
    }

    // The fixture must fail for the stated reason, not incidentally.
    const matched = errors.some((error) => error.includes(fixture.expect_error_contains));
    if (matched) {
      line(PASS, where, fixture.reason);
    } else {
      failures += 1;
      line(FAIL, where, `rejected, but not for "${fixture.expect_error_contains}"`);
      errors.forEach(detail);
    }
  }

  return failures;
}

function main() {
  const { validators, meta } = compileSchemas();

  let failures = checkMetaSchemas(meta);
  if (failures > 0) {
    // Without compiled validators the remaining passes cannot say anything.
    return summary("Schema validation", failures);
  }

  failures += checkCaseRecords(validators, loadCases());
  failures += checkInvalidFixtures(validators, loadInvalidFixtures());

  return summary("Schema validation", failures);
}

process.exit(main());
