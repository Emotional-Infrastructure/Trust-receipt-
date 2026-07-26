# PyPI publishing + evidence-artifact CI — draft

> **Status.** The most repo-independent of the three drafts. The workflows are
> close to paste-ready; the `pyproject.toml` needs your actual package layout,
> module name, and dependencies. `[VERIFY]` marks those.

## Part 1 — PyPI: `pip install trust-receipt-reference`

### 1.1 Claim the name first

Do this before anything else. It is free, takes two minutes, and name squatting
on a governance-adjacent term is a real risk once the repo becomes discoverable.
Register the project on PyPI and on TestPyPI (separate accounts/namespaces).

### 1.2 Use Trusted Publishing, not an API token

PyPI's Trusted Publishing exchanges a GitHub Actions OIDC token for a short-lived
upload token. No long-lived secret in the repo. For a project whose entire thesis
is provenance, publishing via a static token you pasted into repo secrets would be
an unforced irony — and reviewers of this kind of project do look.

Configure at **PyPI → your project → Publishing → Add a new publisher**:

| Field | Value |
|-------|-------|
| Owner | `emotionalinfrastructure` |
| Repository | `Trust-Receipts` |
| Workflow name | `publish.yml` |
| Environment | `pypi` |

### 1.3 `pyproject.toml`

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "trust-receipt-reference"
version = "0.1.1"                      # [VERIFY] keep in lockstep with the git tag
description = "Reference implementation of the Trust Receipt specification: verifiable records of consequential AI actions."
readme = "README.md"
requires-python = ">=3.9"
license = { file = "LICENSE" }         # [VERIFY] confirm LICENSE exists
authors = [{ name = "Emotional Infrastructure" }]
keywords = ["ai-governance", "accountability", "audit", "provenance", "ai-safety", "json-schema"]
classifiers = [
  "Development Status :: 3 - Alpha",
  "Intended Audience :: Developers",
  "Topic :: Security :: Cryptography",
  "Topic :: Software Development :: Quality Assurance",
  "Programming Language :: Python :: 3",
  "Typing :: Typed",
]
dependencies = []                      # [VERIFY] jsonschema? cryptography (once §issuer-auth lands)?

[project.urls]
Homepage      = "https://github.com/emotionalinfrastructure/Trust-Receipts"
Specification = "https://github.com/emotionalinfrastructure/Trust-Receipts/blob/main/SPEC.md"  # [VERIFY path]
Issues        = "https://github.com/emotionalinfrastructure/Trust-Receipts/issues"

[project.scripts]
trust-receipt = "trust_receipt_reference.cli:main"   # [VERIFY] only if a CLI exists

[tool.hatch.build.targets.wheel]
packages = ["src/trust_receipt_reference"]           # [VERIFY] actual layout
```

**Ship the conformance vectors inside the wheel.** This is the single highest-value
packaging decision you can make, and it's easy to miss:

```toml
[tool.hatch.build.targets.wheel.force-include]
"vectors" = "trust_receipt_reference/vectors"        # [VERIFY] vectors dir path
```

Rationale: Tier 3 wants an independent conformance run. If `pip install
trust-receipt-reference` also delivers the vectors, a stranger can run them
without cloning, and a second-language implementer has a canonical fixture set
from a versioned artifact rather than a moving branch. That converts "clone the
repo and figure it out" into `pip install` plus one command — which is roughly
the difference between people doing it and not.

### 1.4 `.github/workflows/publish.yml`

```yaml
name: publish

on:
  release:
    types: [published]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install --upgrade build
      - run: python -m build
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions:
      id-token: write          # required for Trusted Publishing
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
```

Note `permissions: id-token: write` is what makes OIDC work — omitting it is the
usual first-run failure. Trigger is release-published, so publishing is
deliberate rather than a side effect of merging.

### 1.5 Rehearse on TestPyPI

Add a `workflow_dispatch` job pointing at `repository-url:
https://test.pypi.org/legacy/` and run it once before the first real release. A
version number burned on TestPyPI costs nothing; one burned on PyPI is permanent
— PyPI does not allow re-uploading a version, even after deletion.

### 1.6 Version/tag coupling

`version` in `pyproject.toml` and the git tag must not drift — a mismatch here in
*this* project is the same class of defect as the evidence artifact pinning
problem. Either adopt `hatch-vcs` to derive version from the tag, or add a
release-time guard:

```yaml
      - name: Fail if tag and package version disagree
        run: |
          TAG="${GITHUB_REF_NAME#v}"
          PKG=$(python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")
          [ "$TAG" = "$PKG" ] || { echo "tag $TAG != pyproject $PKG"; exit 1; }
```

`hatch-vcs` is the better answer — it makes the drift structurally impossible
rather than merely detected.

---

## Part 2 — Evidence artifact CI (the Tier 1 alternative)

Your plan offers two fixes for `evidence/release-verification.json`: pin it to
the tag, or regenerate it on merge. Pinning is the faster and more honest one,
and I agree with that call — the file *is* a statement about a release, and
labelling it as such is more accurate than making it a rolling statement about
main.

Both, though, is better than either, and cheap: pin the published artifact, and
add CI that **fails when the artifact no longer describes what it claims**. That
turns a documentation fix into an enforced invariant.

`.github/workflows/evidence-check.yml`:

```yaml
name: evidence-check

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0          # need tags

      - name: Check pinned tag exists and artifact matches it
        run: |
          PIN=$(python -c "import json;print(json.load(open('evidence/release-verification.json'))['pinned_to_tag'])")
          echo "artifact pins: $PIN"
          git rev-parse "refs/tags/$PIN" >/dev/null 2>&1 || {
            echo "::error::pinned_to_tag '$PIN' is not a tag in this repository"; exit 1; }

      - name: Regenerate at the pinned tag and diff
        run: |
          PIN=$(python -c "import json;print(json.load(open('evidence/release-verification.json'))['pinned_to_tag'])")
          git checkout "$PIN" -- .                       # [VERIFY] adjust to your generator
          ./scripts/generate-evidence.sh > /tmp/regen.json   # [VERIFY] real generator path
          git checkout HEAD -- .
          diff <(jq -S 'del(.generated_at)' /tmp/regen.json) \
               <(jq -S 'del(.generated_at, .pinned_to_tag)' evidence/release-verification.json) \
            || { echo "::error::evidence artifact does not match regeneration at $PIN"; exit 1; }
```

The `del(.generated_at)` is deliberate — timestamps differ on every run and would
make the check permanently red, which is the usual reason such checks get deleted
within a month.

### Suggested README sentence (Tier 1)

> The verification artifact in `evidence/` describes the tagged release
> `v0.1.1`, not the current tip of `main`. Work merged after that tag —
> including the operational service under `service/` — is outside the scope of
> the published baseline.

That sentence does double duty: it fixes the pinning defect *and* pre-empts the
"2,500 lines of undocumented Node" reading of `service/`, by naming it as
post-baseline work rather than leaving a reader to infer drift.

---

## Ordering

1. Claim the PyPI name — 2 minutes, blocks nothing, protects the namespace
2. Repo description + topics — 5 minutes, gates all of Tier 3
3. Pin the evidence artifact + README sentence — Tier 1, ~30 minutes
4. Repository map rows for `service/` and `demo-worker/` — Tier 1
5. `evidence-check.yml` — converts (3) into an invariant
6. Threat model expansion — Tier 2, and it is the cheapest Tier 2 item
7. Issuer-auth profile + vectors — Tier 2, the load-bearing one
8. PyPI publish — do this *after* (7), so the first widely-installed version is
   the one worth independently exercising
