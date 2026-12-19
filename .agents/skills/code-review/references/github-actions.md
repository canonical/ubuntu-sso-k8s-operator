# GitHub Actions Workflow Review Reference

Use this checklist when reviewing `.github/workflows/*.yml`,
`.github/workflows/*.yaml`, or `.github/actions/*/action.yml` changes.

## 1. Script Injection and Untrusted Inputs

- Flag direct `${{ ... }}` interpolation inside `run:` blocks for any
  attacker-controlled context: `github.event.issue.title`, `issue.body`,
  `comment.body`, `pull_request.title`, `pull_request.body`, `head_ref`,
  commit messages, or workflow dispatch inputs. Pass them via step `env:` and
  quote `"$VAR"` in bash.
- Check `pull_request_target` triggers: never check out and execute untrusted PR
  head code in a `pull_request_target` workflow with write permissions or secrets.
- Check `workflow_run` artifacts: treat downloaded artifacts from untrusted PRs
  as untrusted data before parsing or executing.

## 2. Permissions, Secrets, and Supply Chain

- Verify explicit `permissions:` at workflow or job level following least
  privilege (avoid `permissions: write-all` or implicit broad defaults).
- Check `actions/checkout` steps: set `persist-credentials: false` unless a
  later step genuinely pushes commits/tags.
- Verify third-party actions (`uses:`) are pinned to full 40-character commit
  SHAs with a version comment (e.g., `@<sha> # v4`), matching repository
  conventions.
- Verify secrets are scoped only to the exact steps that require them (e.g., do
  not expose `GITHUB_TOKEN` or write tokens to untrusted or LLM-execution steps
  that do not perform GitHub writes).
- Check `secrets: inherit` usage on reusable workflows; prefer explicit secret
  passing when only one or two secrets are needed.

## 3. Reliability, Concurrency, and Cost

- Check `timeout-minutes` is set on jobs that run external tools, tests, or
  long-lived processes so hung runners do not burn 6 hours of minutes.
- Check `concurrency:` groups and `cancel-in-progress` settings on PR workflows
  (avoid `cancel-in-progress: true` on `main`/release/publish workflows).
- Verify `if:` conditions on `issue_comment` workflows gate on
  `github.event.issue.pull_request` (when PR-only) and `author_association`
  (`MEMBER`, `OWNER`, `COLLABORATOR`) before touching secrets or runners.
- Check bash `set -euo pipefail` (or `set -o pipefail`) when piping commands so
  upstream failures are not masked.
