# Tasks: Charm Configuration Validation

## 1. Tooling Prerequisite

- [x] 1.1 Add `pydantic` to the mypy hook `additional_dependencies` in
  `.pre-commit-config.yaml` so the first Pydantic import in `src/` type checks
  instead of failing with `import-not-found`

## 2. Declared Configuration Schema

- [x] 2.1 Add the `DbSslMode` and `LogLevel` `Literal` type aliases to
  `src/configs.py` alongside the existing `ServiceConfigs` alias
- [x] 2.2 Add the `ConstrainedConfig` Pydantic model to `src/configs.py`
  declaring `db_sslmode` and `log_level` with the defaults declared in
  `charmcraft.yaml` (`""` and `INFO`)
- [x] 2.3 Add the cached `CharmConfig.error` property to `src/configs.py`,
  returning a single message naming every offending option and its rejected
  value, or `None` when the configuration is valid

## 3. Readiness Condition And Status Reporting

- [x] 3.1 Replace `db_sslmode_is_valid` with `charm_config_is_valid` in
  `src/utils.py` and swap the entry in `NOOP_CONDITIONS`
- [x] 3.2 Replace the `db_sslmode`-specific block in `_on_collect_status` in
  `src/charm.py` with a single
  `BlockedStatus(f"Invalid configuration: {error}")`
- [x] 3.3 Guard `_on_run_migration_action` in `src/charm.py` so it fails with the
  validation error before planning configuration files
- [x] 3.4 Delete `VALID_DB_SSLMODES` from `src/constants.py` and drop the stale
  imports from `src/charm.py` and `src/utils.py`
- [x] 3.5 Re-evaluate the `# noqa: C901` on `_on_collect_status` in
  `src/charm.py` now that the handler is shorter, and remove it if the mccabe
  complexity limit of 10 is satisfied (retained: `ruff check --select C901`
  still reports 11 > 10, because the new branch replaces the old one
  one-for-one)

## 4. Unit And Integration Tests

- [x] 4.1 Add `ConstrainedConfig` and `CharmConfig.error` tests to
  `tests/unit/test_configs.py` covering valid values, declared defaults when
  unset, an invalid `db_sslmode`, an invalid `log_level`, and both invalid at
  once reported in one message
- [x] 4.2 Update the two `db_sslmode` tests in
  `tests/unit/test_charm.py::TestCollectStatusEvent` for the new message and add
  an invalid `log_level` blocked-status test, asserting on the option name and
  rejected value rather than Pydantic's phrasing
- [x] 4.3 Add a unit test asserting that holistic reconciliation pushes no
  configuration files, does not restart the workload, and defers no event while
  the configuration is invalid
- [x] 4.4 Add a `run-migration` action test in `tests/unit/test_actions.py`
  asserting the action fails and does not plan configuration files while the
  configuration is invalid
- [x] 4.5 Add an integration test in `tests/integration/test_charm.py` that sets
  an illegal `log_level`, waits for blocked status, then resets it and waits for
  active status

## 5. Verification

- [x] 5.1 Run `tox` and confirm formatting, linting, and unit tests pass with no
  warnings
- [x] 5.2 Run `pre-commit run mypy --all-files` and confirm the declared schema
  type checks cleanly (required unblocking two pre-existing failures that had
  masked all type checking: the `src.constants` / `constants` dual-module
  collision in `tests/integration/test_charm.py`, and missing stubs for
  `github` / `openrouter` in `scripts/ai_code_review.py`)
