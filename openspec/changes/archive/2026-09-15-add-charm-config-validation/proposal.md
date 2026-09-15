# Proposal: Charm Configuration Validation

## Why

`ops` validates charm configuration only against the coarse Juju types
(`string`, `int`, `float`, `boolean`, `secret`), and the Juju configuration
schema has no vocabulary for constraining values, so every option whose legal
values form a closed set must be validated by the charm itself
(canonical/ubuntu-sso-k8s-operator#168).

Today that validation is hand-rolled for exactly one option: `db_sslmode` is
checked against the `VALID_DB_SSLMODES` set in `src/constants.py` by the
`db_sslmode_is_valid` predicate in `src/utils.py`, with a bespoke
`BlockedStatus` message assembled in `_on_collect_status`. `log_level` documents
an identical closed set (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) in
`charmcraft.yaml` but nothing enforces it, so a misspelled level is delivered to
the workload as `DJANGO_LOG_LEVEL` and only fails later inside Django.

Replacing the imperative per-option check with a declared schema removes the
duplication, closes the `log_level` gap, and gives any future constrained option
the same treatment without new plumbing.

## What Changes

- **Declare the constrained options**: add a `ConstrainedConfig` Pydantic model
  to `src/configs.py` declaring `db_sslmode` and `log_level` as `typing.Literal`
  unions. The model becomes the single declaration of legal values.
- **Expose one validation result**: add a cached `CharmConfig.error` property
  returning a human-readable message naming every offending option and its
  value, or `None` when the configuration is valid.
- **Generalise the readiness predicate**: replace `db_sslmode_is_valid` with
  `charm_config_is_valid` in `src/utils.py` and in `NOOP_CONDITIONS`, so any
  invalid option withholds holistic reconciliation.
- **Generalise the blocked status**: replace the `db_sslmode`-specific block in
  `_on_collect_status` with a single
  `BlockedStatus(f"Invalid configuration: {error}")`.
- **Guard the `run-migration` action**: fail the action instead of rendering and
  pushing configuration files built from an invalid configuration.
- **Remove the hand-rolled artefacts**: delete `VALID_DB_SSLMODES` from
  `src/constants.py` and `db_sslmode_is_valid` from `src/utils.py`.
- **Keep type checking working**: add `pydantic` to the mypy hook's
  `additional_dependencies` in `.pre-commit-config.yaml`.

`charmcraft.yaml` is unchanged: both option descriptions already document their
legal values, and no configuration option, action, or integration is added,
removed, or retyped.

## Capabilities

### New Capabilities

- `charm-config-validation`: Validate charm configuration options whose legal
  values form a closed set against a declared schema, block the unit with an
  actionable message when validation fails, and withhold reconciliation so the
  workload keeps its last known good configuration.

### Modified Capabilities

<!-- None. `database-ssl-support` already requires BlockedStatus and skipped
     reconciliation for an invalid `db_sslmode`; this change preserves that
     behaviour and only relocates its implementation. -->

## Impact

- **Affected Code**:
  - `src/configs.py`: `DbSslMode` and `LogLevel` type aliases,
    `ConstrainedConfig` model, `CharmConfig.error`.
  - `src/utils.py`: `db_sslmode_is_valid` replaced by `charm_config_is_valid`;
    `NOOP_CONDITIONS`.
  - `src/charm.py`: `_on_collect_status` status block, imports, and the
    `run-migration` action guard.
  - `src/constants.py`: `VALID_DB_SSLMODES` removed.
  - `tests/unit/test_configs.py`, `tests/unit/test_charm.py`,
    `tests/unit/test_actions.py`, `tests/integration/test_charm.py`.
  - `.pre-commit-config.yaml`: mypy `additional_dependencies`.
- **Dependencies**: none added. `pydantic>=2.0,<3.0` is already declared in
  `pyproject.toml` and pinned in `uv.lock`, previously unused in `src/`.
- **APIs & Relations**: no changes to Juju configuration options, actions, or
  relations. Operator-visible changes: the `BlockedStatus` message for an
  invalid `db_sslmode` is reworded, and an invalid `log_level` now blocks the
  unit instead of being silently accepted.
