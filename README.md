# ci

Shared GitHub Actions workflows for `sipyourdrink-ltd` repositories. A repository imports a workflow with `uses:` and keeps only a short caller file, so a fix lands here once instead of in every copy.

| Workflow | What it runs |
|---|---|
| [`node-ci.yml`](.github/workflows/node-ci.yml) | `npm ci`, then each of `lint typecheck test build` that the repository defines (`npm run --if-present`), then `npm audit --omit=dev` |
| [`links.yml`](.github/workflows/links.yml) | [lychee](https://github.com/lycheeverse/lychee) link check for Markdown/HTML, optionally offline |
| [`self-check.yml`](.github/workflows/self-check.yml) | actionlint and zizmor on this repository's own workflows |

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
  links:
    uses: sipyourdrink-ltd/ci/.github/workflows/links.yml@<commit-sha> # v1.N
    with:
      paths: "README.md"
```

Pin `uses:` to a commit SHA with the tag as a comment; Dependabot (`package-ecosystem: github-actions`) keeps the pin current.

### Inputs of `node-ci.yml`

| Input | Default | Meaning |
|---|---|---|
| `runs-on` | `"ubuntu-latest"` | Runner as JSON. Private repositories: `'["self-hosted","linux","vps"]'` |
| `node-version` | `22` | Node.js version |
| `working-directory` | `.` | Directory with `package.json` and `package-lock.json` |
| `scripts` | `lint typecheck test build` | npm scripts run in order; missing ones are skipped, so a misspelt name is skipped too |
| `audit-level` | `high` | `npm audit --omit=dev` threshold; empty disables it |
| `timeout-minutes` | `20` | Job timeout |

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

`lychee-action` evaluates its `args` with `eval`, which zizmor cannot see through. `links.yml` therefore accepts only letters, digits, `.`, `_`, `-`, `/`, `*` and `?` in `paths` (no leading `-`), and only letters, digits, `.`, `_`, `-` and `/` in `root-dir` (no `..`). It single-quotes every path, so globs such as `docs/**/*.md` reach lychee unexpanded and lychee matches every depth.

## Releases

Callers pin a commit SHA with the tag as a comment, and Dependabot moves the pin when a newer tag exists. After a change merges to `main`, tag the merge commit with the next `v1.N` (annotated, `git tag -a v1.N -m "..." <sha>`) and push the tag. A merge without a tag reaches no caller. Breaking input changes go to `v2`.

In callers, list `sipyourdrink-ltd/*` under `cooldown.exclude` in `dependabot.yml` so these bumps are not held back by the cooldown meant for third-party releases.

## License

Apache-2.0
