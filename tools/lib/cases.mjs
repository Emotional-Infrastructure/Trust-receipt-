// Loading of example cases.
//
// A case is a directory under examples/cases/ holding one case.json manifest
// plus the record files that make up a single governed workflow: the
// non-human identities involved, the authority grants issued to them, and the
// Trust Receipt produced for the action. Records are classified by shape, so
// file names are for humans and carry no meaning for the loader.

import { existsSync, readdirSync, statSync } from "node:fs";
import { basename, join } from "node:path";

import { classify, readJson, REPO_ROOT } from "./schemas.mjs";

export const CASES_DIR = join(REPO_ROOT, "examples", "cases");
export const INVALID_DIR = join(REPO_ROOT, "examples", "invalid");
export const MANIFEST = "case.json";

export function caseDirectories() {
  if (!existsSync(CASES_DIR)) return [];
  return readdirSync(CASES_DIR)
    .filter((name) => statSync(join(CASES_DIR, name)).isDirectory())
    .sort();
}

/**
 * Load one case directory.
 *
 * Throws on a malformed case (missing manifest, unclassifiable record, no
 * receipt), because that is an authoring error rather than a governance
 * finding — the conformance engine should never be handed a broken case and
 * report it as a policy failure.
 */
export function loadCase(name) {
  const dir = join(CASES_DIR, name);
  const manifestPath = join(dir, MANIFEST);
  if (!existsSync(manifestPath)) {
    throw new Error(`case "${name}" has no ${MANIFEST}`);
  }

  const manifest = readJson(manifestPath);
  const records = { identity: [], grant: [], receipt: [] };
  const files = [];

  for (const file of readdirSync(dir).sort()) {
    if (!file.endsWith(".json") || file === MANIFEST) continue;
    const path = join(dir, file);
    const record = readJson(path);
    const kind = classify(record);
    if (!kind) {
      throw new Error(`case "${name}": cannot classify ${file} as identity, grant, or receipt`);
    }
    records[kind].push(record);
    files.push({ file, kind, record, path });
  }

  if (records.receipt.length !== 1) {
    throw new Error(
      `case "${name}": expected exactly one receipt, found ${records.receipt.length}`,
    );
  }

  return {
    name,
    dir,
    manifest,
    files,
    identities: records.identity,
    grants: records.grant,
    receipt: records.receipt[0],
    // Index by ID so invariant checks can resolve references the way a
    // registry would, rather than by array position.
    identityById: byId(records.identity, "identity_id"),
    grantById: byId(records.grant, "grant_id"),
  };
}

export function loadCases() {
  return caseDirectories().map(loadCase);
}

function byId(records, field) {
  const map = new Map();
  for (const record of records) {
    map.set(record[field], record);
  }
  return map;
}

/**
 * Schema-invalid fixtures, listed in examples/invalid/manifest.json.
 *
 * These exist so the harness proves the schemas reject bad records, not only
 * that they accept good ones (workbook test CT-022).
 */
export function loadInvalidFixtures() {
  const manifestPath = join(INVALID_DIR, "manifest.json");
  if (!existsSync(manifestPath)) return [];

  const manifest = readJson(manifestPath);
  return manifest.fixtures.map((fixture) => ({
    ...fixture,
    name: basename(fixture.file),
    record: readJson(join(REPO_ROOT, fixture.file)),
  }));
}
