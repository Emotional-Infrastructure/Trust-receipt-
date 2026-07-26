// Schema loading and compilation for the three NHIG record types.
//
// The schemas are draft 2020-12 and reference one another only through their
// own $defs, so a single Ajv instance holding all three is enough to resolve
// every $ref and to validate each schema against the 2020-12 meta-schema.

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

export const REPO_ROOT = fileURLToPath(new URL("../..", import.meta.url));
export const SCHEMA_DIR = join(REPO_ROOT, "schemas");

// Record kind -> schema file. The kind is also how a loaded record is
// classified, via the discriminator below.
export const SCHEMA_FILES = {
  identity: "nhi_identity.schema.json",
  grant: "nhi_authority_grant.schema.json",
  receipt: "trust_receipt_nhi_extension.schema.json",
};

// Each record type carries exactly one of these top-level identifiers, so a
// record's kind can be read off the record itself with no external metadata.
const DISCRIMINATORS = {
  identity_id: "identity",
  grant_id: "grant",
  receipt_id: "receipt",
};

export function readJson(path) {
  return JSON.parse(readFileSync(path, "utf8"));
}

export function loadSchemas() {
  const schemas = {};
  for (const [kind, file] of Object.entries(SCHEMA_FILES)) {
    schemas[kind] = readJson(join(SCHEMA_DIR, file));
  }
  return schemas;
}

/** Every .json file in the schemas directory, so stray files are caught too. */
export function schemaFileNames() {
  return readdirSync(SCHEMA_DIR)
    .filter((name) => name.endsWith(".json"))
    .sort();
}

export function createAjv() {
  const ajv = new Ajv2020({
    strict: true,
    allErrors: true,
    // The records are governance evidence, not API input: a date-time field
    // that is a plausible-looking but impossible timestamp should fail.
    validateFormats: true,
  });
  addFormats(ajv);
  return ajv;
}

/**
 * Compile all three schemas.
 *
 * Returns { validators, meta } where `meta` reports whether each schema is
 * itself a valid 2020-12 schema. Meta-schema validation was listed as open
 * work in the v0.1 package; Ajv performs it as part of compilation with
 * strict mode on, and this surfaces the result explicitly.
 */
export function compileSchemas() {
  const ajv = createAjv();
  const schemas = loadSchemas();
  const validators = {};
  const meta = {};

  for (const [kind, schema] of Object.entries(schemas)) {
    const valid = ajv.validateSchema(schema);
    meta[kind] = {
      $id: schema.$id,
      valid,
      errors: valid ? [] : (ajv.errors ?? []).map(formatError),
    };
    if (valid) {
      validators[kind] = ajv.compile(schema);
    }
  }

  return { ajv, validators, meta };
}

export function classify(record) {
  if (record === null || typeof record !== "object" || Array.isArray(record)) {
    return null;
  }
  const kinds = Object.entries(DISCRIMINATORS)
    .filter(([field]) => field in record)
    .map(([, kind]) => kind);
  return kinds.length === 1 ? kinds[0] : null;
}

export function formatError(error) {
  const at = error.instancePath || "/";
  const params = Object.entries(error.params ?? {})
    .map(([key, value]) => `${key}=${JSON.stringify(value)}`)
    .join(", ");
  return `${at} ${error.message}${params ? ` (${params})` : ""}`;
}

/** Validate one record against the schema for its kind. */
export function validateRecord(validators, kind, record) {
  const validate = validators[kind];
  if (!validate) {
    return { valid: false, errors: [`no compiled validator for kind "${kind}"`] };
  }
  const valid = validate(record);
  return { valid, errors: valid ? [] : (validate.errors ?? []).map(formatError) };
}
