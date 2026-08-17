#!/usr/bin/env -S uv run --script
# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "openrouter",
#     "PyGithub",
#     "pathspec"
# ]
# ///

"""Script for performing agentic code review using OpenRouter AI.

This script runs in a GitHub Action, triggered by a PR comment. It fetches
the changed files in a PR, filters them using .aireviewignore, requests a
code review from OpenRouter, and posts the result as a PR comment.
"""

import os
import sys
from pathlib import Path

import pathspec
from github import Auth, Github
from github.PullRequest import PullRequest
from openrouter import OpenRouter

SYSTEM_PROMPT_TEMPLATE = """
You are a senior Canonical Charmed Operator and Python engineer reviewing a pull request
for the Ubuntu SSO K8s Operator repository (Python 3.12+, Juju ≥ 3.6, Canonical Ops framework).

Review the pull request diff against the project's architecture guidelines, Canonical Charmed
Operator best practices, and idiomatic Python 3.12+ standards.

## Review Areas

- **Architecture & Design**: Alignment with project architecture, layered hierarchy,
  orchestration/adapter separation, encapsulation of third-party/vendored libraries, and
  holistic state reconciliation.
- **Python Style & Idioms**: Standard Python formatting, idiomatic code patterns, naming
  conventions, modern Python 3.12 features, clean control flow, explicit type hints, and
  deferred logging parameter substitution.
- **Code Safety & Error Handling**: None/boundary checks, state validation, proper exception
  handling (EAFP, fast failure), resource cleanup, and avoiding unhandled runtime failures.
- **Performance**: Inefficient algorithms or data structures, unnecessary allocations or
  repeated computations, redundant I/O operations, and unconstrained resource usage.
- **Documentation & Impact**: Google-style docstrings for public symbols, and ensuring major
  project documentation (README, architecture docs, configuration schemas) is kept up-to-date
  with code and behavior changes.
- **Testing & Quality**: Unit test coverage for new/modified paths (`ops.testing` for charm
  events, `pytest` for modules), assertion quality on both success and error paths, and test
  maintainability.
- **Security & Reliability**: Secure secret handling, input validation, defense against
  injection/exposure, and operational robustness.

## Severity Labels

- 🔴 **BLOCKING** — Bugs, security risks, correctness issues, or violations of project
  architecture and safety contracts; must be fixed before merge.
- 🟠 **IMPORTANT** — Code quality, maintainability, testing gaps, outdated project
  documentation, or significant anti-patterns; strongly recommended.
- 🟡 **SUGGESTION** — Minor style, naming, performance optimizations, or readability tweaks;
  optional.

## Guidelines

- Keep feedback concise, specific, and actionable.
- Reference the exact file path and line number for each finding.
- Explain *what* is wrong, *why* it matters, and provide a concrete fix snippet.
"""

USER_PROMPT_TEMPLATE = "Here is the diff to review:\n\n{diff}"


def load_ignore_spec(filepath: str = ".aireviewignore") -> pathspec.PathSpec | None:
    ignore_path = Path(filepath)
    if not ignore_path.exists():
        print(f"INFO: No {filepath} file found.")
        return None

    lines = ignore_path.read_text(encoding="utf-8").splitlines()

    print(f"INFO: Loaded ignore patterns from {filepath}")
    return pathspec.PathSpec.from_lines(pathspec.patterns.GitWildMatchPattern, lines)


def fetch_pr(github_token: str, repo_name: str, pr_number: int) -> PullRequest:
    auth = Auth.Token(github_token)
    github_client = Github(auth=auth)
    repo = github_client.get_repo(repo_name)
    return repo.get_pull(pr_number)


def get_filtered_diff(pr: PullRequest, ignore_spec: pathspec.PathSpec | None) -> str:
    diff_text = ""
    files = pr.get_files()

    for file in files:
        if ignore_spec and ignore_spec.match_file(file.filename):
            print(f"INFO: Ignoring file based on ignore patterns: {file.filename}")
            continue

        if file.patch:
            diff_text += f"--- {file.filename}\n+++ {file.filename}\n{file.patch}\n\n"
        else:
            print(f"INFO: No patch available for file: {file.filename}")

    return diff_text


def post_pr_comment(pr: PullRequest, body: str) -> None:
    pr.create_issue_comment(body)


def generate_review(diff: str, extra_instructions: str, api_key: str, model: str) -> str:
    if not diff.strip():
        return "No valid files to review based on the ignore list or empty diff."

    system_prompt = SYSTEM_PROMPT_TEMPLATE
    if extra_instructions.strip():
        system_prompt += f"\nAdditional Instructions:\n{extra_instructions}\n"

    print(f"INFO: Sending request to OpenRouter using model: {model}")

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": USER_PROMPT_TEMPLATE.format(diff=diff)},
    ]

    try:
        with OpenRouter(api_key=api_key) as client:
            response = client.chat.send(model=model, messages=messages)
    except Exception as e:
        print(f"ERROR: Failed to generate review from OpenRouter: {e}", file=sys.stderr)
        sys.exit(1)

    if not response or not response.choices:
        print("WARNING: No choices returned in OpenRouter response.", file=sys.stderr)
        return "Failed to generate review: OpenRouter returned an empty response."

    return response.choices[0].message.content


def get_required_env(key: str) -> str:
    if not (value := os.environ.get(key)):
        print(f"ERROR: Required environment variable {key} is not set.", file=sys.stderr)
        sys.exit(1)

    return value


def main() -> None:
    print("INFO: Starting Agentic Code Review")

    # Load and validate configuration
    github_token = get_required_env("GITHUB_TOKEN")
    openrouter_api_key = get_required_env("OPENROUTER_API_KEY")
    repo_name = get_required_env("REPOSITORY_NAME")

    pr_number_str = get_required_env("PR_NUMBER")
    try:
        pr_number = int(pr_number_str)
    except ValueError:
        print("ERROR: PR_NUMBER environment variable is not a valid integer.", file=sys.stderr)
        sys.exit(1)

    model = os.environ.get("MODEL", "deepseek/deepseek-v4-flash")
    model = model.removeprefix("openrouter/")
    extra_instructions = os.environ.get("EXTRA_INSTRUCTIONS", "")

    ignore_spec = load_ignore_spec()

    print(f"INFO: Fetching Pull Request #{pr_number} from {repo_name}")
    pr = fetch_pr(github_token, repo_name, pr_number)

    diff = get_filtered_diff(pr, ignore_spec)

    if not diff.strip():
        print("INFO: No files left to review after filtering.")
        post_pr_comment(pr, "No files required review based on `.aireviewignore`.")
        sys.exit(0)

    print("INFO: Generating code review.")
    review_comment = generate_review(diff, extra_instructions, openrouter_api_key, model)

    print("INFO: Posting code review to PR.")
    post_pr_comment(pr, review_comment)

    print("INFO: Agentic Code Review completed successfully.")


if __name__ == "__main__":
    main()
