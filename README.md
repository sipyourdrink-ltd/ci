# ci

Shared GitHub Actions workflows for `sipyourdrink-ltd` repositories. A repository imports a workflow with `uses:` and keeps only a short caller file, so a fix lands here once instead of in every copy.

| Workflow | What it runs |
|---|---|
| [`node-ci.yml`](.github/workflows/node-ci.yml) | `npm ci`, then each of `lint typecheck test build` that the repository defines (`npm run --if-present`), then `npm audit --omit=dev` |
| [`static-site-ci.yml`](.github/workflows/static-site-ci.yml) | Static HTML/JSON validation (`<title>` presence, strict finite JSON parsing), zero-emoji UI hygiene, and repo-defined Python check scripts (e.g. `tools/check_i18n.py`) for zero-Node sites |
| [`ui-hygiene.yml`](.github/workflows/ui-hygiene.yml) | Enforces the studio-wide zero-emoji policy across UI source and JSON paths and validates strict JSON syntax (e.g. `shared-legal.json`, `phosphor.json`, `design.lock.json`) |
| [`links.yml`](.github/workflows/links.yml) | [lychee](https://github.com/lycheeverse/lychee) link check for Markdown/HTML, optionally offline |
| [`self-check.yml`](.github/workflows/self-check.yml) | Evidence-validator regression tests, actionlint and zizmor on this repository's own workflows, plus end-to-end runs of `links.yml`, `ui-hygiene.yml`, and `static-site-ci.yml` |

## User journey evidence

These small, dependency-free checks help a product report what was actually tested:

- [Agent Plugins and MCP](docs/agent-plugin-contract.md): package validation, installation, a useful call in the named client, recovery and removal. Keep documented support, protocol test harnesses and actual assistant trials separate.
- [Accessibility](docs/accessibility.md): keyboard, focus, contrast, reflow, reduced motion, real browser zoom and VoiceOver. Record the exact source and the version actually served.

The validators check a receipt's structure and consistency. They do not run a browser, install a plugin, verify an external evidence link or certify a product. Honest unknown and not-applicable results remain visible. Product owners retain their own journey tests and deployment process.

Use the files from a checkout pinned to a release commit. The contracts and checks are public and self-contained; no private design repository, credentials, overlay or hosted service is required. See the linked contracts for commands and required evidence.

## Use

```yaml
# .github/workflows/ci.yml in the calling repository
name: CI
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
jobs:
  node:
    uses: sipyourdrink-ltd/ci/.github/workflows/node-ci.yml@<commit-sha> # v1.N
  ui:
    uses: sipyourdrink-ltd/ci/.github/workflows/ui-hygiene.yml@<commit-sha> # v1.N
    with:
      paths: "app components"
  links:
    uses: sipyourdrink-ltd/ci/.github/workflows/links.yml@<commit-sha> # v1.N
    with:
      paths: "README.md"
```

Pin `uses:` to the commit that a `v1.N` tag points to, with the tag as a comment; Dependabot (`package-ecosystem: github-actions`) keeps the pin current. See [Releases](#releases).

### Inputs of `node-ci.yml`

| Input | Default | Meaning |
|---|---|---|
| `runs-on` | `"ubuntu-latest"` | Runner as JSON. Private repositories: `'["self-hosted","linux","vps"]'` |
| `node-version` | `22` | Node.js version |
| `working-directory` | `.` | Directory with `package.json` and `package-lock.json` |
| `scripts` | `lint typecheck test build` | npm scripts run in order; missing ones are skipped, so a misspelt name is skipped too |
| `audit-level` | `high` | `npm audit --omit=dev` threshold; empty disables it |
| `timeout-minutes` | `20` | Job timeout |

### Inputs of `static-site-ci.yml`

| Input | Default | Meaning |
|---|---|---|
| `runs-on` | `"ubuntu-latest"` | Runner as JSON, as for `node-ci.yml` |
| `site-dir` | `site` | Relative directory containing HTML/CSS/JS/JSON files (must contain ≥1 `.html` or `.json` file) |
| `check-scripts` | empty | Space-separated relative Python scripts to run via `python3 -- <script>` (e.g. `tools/check_i18n.py tools/sync_design.py`) |
| `timeout-minutes` | `10` | Job timeout |

### Inputs of `ui-hygiene.yml`

| Input | Default | Meaning |
|---|---|---|
| `runs-on` | `"ubuntu-latest"` | Runner as JSON, as for `node-ci.yml` |
| `paths` | `.` | Space-separated existing relative directories or files to scan (must match ≥1 `.ts`/`.tsx`/`.js`/`.jsx`/`.html`/`.css`/`.json` file) |
| `exclude-substr` | `packages/templates public/cv/layouts tests __tests__` | Space-separated relative path prefixes (when containing `/`) or directory segment names to skip |
| `timeout-minutes` | `5` | Job timeout |

### Inputs of `links.yml`

| Input | Default | Meaning |
|---|---|---|
| `runs-on` | `"ubuntu-latest"` | Runner as JSON, as for `node-ci.yml` |
| `paths` | `README.md` | Space-separated files or globs to check |
| `offline` | `false` | Check only local files and anchors, no network |
| `root-dir` | empty | Folder that root-relative links (`/privacy/`) resolve against, relative to the repository root, e.g. `site` for a static site |

## Runners

- **Public repositories** run on GitHub-hosted runners (`ubuntu-latest`).
- **Private repositories** run on a self-hosted runner on our own VPS, in a runner group that only private repositories may use. See [docs/vps-runner.md](docs/vps-runner.md).
- A public repository never runs on the self-hosted runner (enforced by the runner group's repository access, not by these workflows), because anyone can open a pull request against it, and a public repository never builds private code, because its logs and artifacts are public.

## Security defaults

Every workflow sets `permissions: contents: read`, checks out with `persist-credentials: false`, pins third-party actions to commit SHAs and passes inputs through environment variables rather than `${{ }}` inside `run:`. `self-check.yml` checks this with actionlint and a pinned zizmor version.

`lychee-action` runs `eval lychee … ${ARGS}` with `ARGS` unquoted, so bash expands globs in `ARGS` against the checkout and then evaluates the result as code; zizmor cannot see through this. `links.yml` therefore never puts a path or glob into `ARGS`. It writes the `paths` entries to a file under `$RUNNER_TEMP` and passes `--files-from`, so lychee expands the globs itself (`docs/**/*.md` matches every depth). `ARGS` holds only options and absolute directories made of letters, digits, `.`, `_`, `-` and `/`, and the step fails if anything else gets in. Inputs are limited as well: `paths` to letters, digits, `.`, `_`, `-`, `/`, `*` and `?` with no leading `-`; `root-dir` to letters, digits, `.`, `_`, `-` and `/`, not starting with `/` or `-`, without `..`.

## Releases

- After a change merges to `main`, tag the merge commit with the next `v1.N` (annotated: `git tag -a v1.N -m "..." <sha>`) and push the tag. Breaking input changes go to `v2.0`.
- Callers pin the commit of a `v1.N` tag, not a branch commit. Dependabot looks up the tag that points at the pinned commit (the `# v1.N` comment is only rewritten, not read) and proposes newer tags of the same shape, `v1.N` → `v1.M`. A merge that is not tagged reaches no caller pinned this way.
- A caller pinned to an untagged commit gets the latest commit on `main` proposed instead, so pin tagged commits only.
- `v1` (on `2fd0199`) is the first release and has a one-part name; Dependabot does not move a `v1` pin to `v1.N`. Repin such callers once by hand.
- In callers, list `sipyourdrink-ltd/*` under `cooldown.exclude` in `dependabot.yml` so these bumps are not held back by the cooldown meant for third-party releases.

## License

Apache-2.0
