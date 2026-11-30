# GitHub Actions Workflow Review Reference

Use this lens when reviewing `.github/workflows/*.yml`,
`.github/workflows/*.yaml`, or `.github/actions/*/action.yml` changes.

## Script Injection and Untrusted Triggers

- Flag direct `${{ ... }}` interpolation inside `run:` blocks for any
  attacker-controlled value (`github.event.issue.title`, `issue.body`,
  `comment.body`, `pull_request.title`, `pull_request.body`, `head_ref`,
  commit messages, or dispatch inputs). Pass them via `env:` and quote
  `"$VAR"` in bash.
- Flag `pull_request_target` workflows that check out or execute untrusted PR
  head code while holding write permissions or secrets.
- Check `workflow_run` workflows for unsafe consumption of artifacts produced by
  untrusted PR runs.

## Permissions, Secrets, and Supply Chain

- Check `permissions:` at workflow and job levels for least privilege (avoid
  broad `write-all` or unnecessary `contents: write`).
- Verify `actions/checkout` uses `persist-credentials: false` unless a later
  step needs to push commits or tags.
- Verify third-party actions (`uses:`) are pinned to full 40-character commit
  SHAs with version comments (`@<sha> # v4`) per repository norms.
- Ensure sensitive tokens (`GITHUB_TOKEN` with write scopes, API keys) are
  scoped only to the exact steps that need them, never exposed to untrusted
  steps or LLM inference steps that do not perform GitHub writes.
- Prefer explicit `secrets:` passing over `secrets: inherit` when calling
  reusable workflows.

## Reliability and Cost Controls

- Verify jobs running tests, builds, or external tools set `timeout-minutes`.
- Check `concurrency:` and `cancel-in-progress` (never cancel in-progress runs
  on `main` or release/publish workflows).
- On `issue_comment` triggers, verify `if:` gates on
  `github.event.issue.pull_request` (when PR-only) and `author_association`
  (`MEMBER`, `OWNER`, `COLLABORATOR`) before allocating runners or secrets.
- Check `set -euo pipefail` (or `set -o pipefail`) when shell pipes are used.
