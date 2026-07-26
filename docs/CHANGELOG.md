# Changelog

## Unreleased — build harness for v0.1

Turns the v0.1 governance package into a repository that can be validated
automatically. The control profile, workstream note, workbook, and the three
schemas are carried over from `NHIG_Governance_Package_v0.1`; the changes below
are additions on top, plus one schema correction.

### Schema correction

**`schemas/nhi_identity.schema.json` — `provider` was unsatisfiable.**

v0.1 expressed the provider as an `allOf` over two subschemas:

```json
"provider": {
  "allOf": [
    { "$ref": "#/$defs/organization" },
    { "type": "object", "required": ["external", "trust_status"], "...": "..." }
  ]
}
```

`$defs/organization` sets `additionalProperties: false` and declares only
`organization_id` and `organization_name`. Under JSON Schema, `additionalProperties`
is evaluated against the properties declared in that same subschema, so the
first branch rejects `external` and `trust_status` while the second branch
requires them. No object satisfies both, which made every identity record
unrepresentable — the `provider` property is required.

`provider` now points at a new `$defs/provider_organization`: one closed object
carrying `organization_id`, `organization_name`, `external`, `trust_status`,
`service_name`, and `agreement_reference`, requiring the same four fields the
v0.1 text required. The field set, types, enum values, and length limits are
unchanged; only the composition is. Records that v0.1 *intended* to accept are
accepted, and unknown fields, bad `trust_status` values, and a missing
`external` are still rejected — `test/schemas.test.mjs` covers all four.

The v0.1 release notes recorded that "all three JSON files pass JSON syntax
validation". Syntax validation cannot detect an unsatisfiable schema; validating
example records against the schema does, on the first record.

### Added

- **Workbook extraction** (`tools/extract_workbook.py`, `workbook/data/`) — the
  seven workbook sheets as JSON and CSV so the content is diffable and testable
  rather than locked in a binary. Standard library only. `--check` fails the
  build when the committed extraction no longer matches the workbook.
- **Schema validation** (`tools/validate.mjs`) — meta-schema validation against
  JSON Schema 2020-12, every example record against its schema, and every
  negative fixture checked to fail *for the reason its manifest states*. This
  closes the "JSON Schema meta-schema validation remains future work" item in
  the package overview.
- **Conformance harness** (`tools/conformance.mjs`, `tools/lib/invariants.mjs`) —
  the mechanically checkable part of the ten governing invariants in section 7
  of the control profile, reported against the invariant and control each
  finding comes from. MUST-level breaches are violations and fail the build;
  SHOULD-level gaps are advisories and do not.
- **Example cases** (`examples/cases/`) — nine cases: three conformant
  workflows, including the low-risk and consequential retail pilots the v0.1
  notes asked for, and six that are schema-valid but violate named invariants.
  Each case declares the outcome the harness must reach, so a check that stops
  reporting *or* starts over-reporting fails.
- **Negative schema fixtures** (`examples/invalid/`) — records that must be
  rejected, with the expected error recorded per fixture (workbook test CT-022).
- **Tests** (`test/`) — 116 checks over the schemas, the invariant engine, and
  the consistency between the workbook data and the control profile prose
  (control ids and titles, conformance class membership against section 11,
  cross-references, risk-to-threat numbering).
- **Example signing** (`tools/sign_examples.py`, `tools/verify_examples.py`,
  `examples/trust-store.json`) — the example grants and receipts carry real
  Ed25519 signatures over the RFC 8785 canonical form of a signing object
  binding content digest, algorithm, key id, and record type. Canonicalization
  reuses `src/trust_receipt_reference/jcs.py` rather than a second
  implementation. Verification fails closed with a distinct code per failure;
  `tests/test_example_integrity.py` exercises each. Signing is deterministic
  from fixed seeds, so CI can assert a byte-identical re-signing.
- **CI** (`.github/workflows/governance-package.yml`) — runs the full build on
  push and pull request, separately from the reference implementation's
  `ci.yml`.

### Not addressed

These remain open from the v0.1 next-release list and are not attempted here:

- Reconciling the two integrity models in this repository. The
  issuer-authentication profile binds keys by `(issuer_id, key_id)`; the v0.1
  `integrity` block has no issuer field and is a closed schema, so example
  signing binds by `key_id` alone. The stronger binding is the right one.
- Revocation propagation objectives and operational metrics.
- Evidence retention, privacy, and deletion rules by data class and jurisdiction.
- Independent technical, privacy, accessibility, legal, and human-factors review.
