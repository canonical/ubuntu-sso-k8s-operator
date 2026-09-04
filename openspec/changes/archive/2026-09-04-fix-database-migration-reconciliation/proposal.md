# Proposal: Fix Database Migration Reconciliation

## Why

During initial deployment or setup before public ingress is integrated, the
charm fails to execute database migrations and becomes stuck in
`waiting: Waiting for database migration`. This happens because configuration
rendering is gated behind `public_ingress_integration_exists` in
`NOOP_CONDITIONS`, while `_on_database_created` procedurally triggers
`manage.py migrate` without `settings.py` present on the workload container
filesystem.

Furthermore, procedural migration in `_on_database_created` prevents automatic
retry on transient failures, does not reconcile migrations upon charm upgrade,
and does not execute migrations when leadership changes.

Decoupling configuration rendering from public ingress (leveraging existing
fallback hostnames/URLs) and moving database migration into the holistic
reconciliation flow resolves these failure modes and aligns migration with the
charm's architectural principles.

## What Changes

- **Decouple Config Rendering from Public Ingress**: Remove
  `public_ingress_integration_exists` from `NOOP_CONDITIONS` so container
  configuration files (`settings.py`, SAML certificates/keys, Database CA) are
  rendered and pushed as soon as database, secrets, and peer prerequisites are
  satisfied.
- **Holistic Database Migration Reconciliation**: Execute database migration
  during `_holistic_handler` when `self.migration_needed` is true on the leader
  unit, automatically recording the migration version in peer relation data
  upon success.
- **Simplify Event Handlers**: Streamline `_on_database_created` to delegate
  purely to `self._holistic_handler(event)`.
- **Harden Migration Readiness Predicates**: Update `migration_needed` property
  to verify `database_resource_is_created(self)` and non-empty
  `migration_version` before declaring migration needed, preventing
  false-positive migration waiting statuses when no database relation exists.
- **Harden `run-migration` Action**: Validate database resource readiness and
  ensure container configuration files are rendered via
  `_pebble_service.plan(...)` before executing CLI migration in
  `_on_run_migration_action`.

## Capabilities

### New Capabilities

- `database-migration-reconciliation`: Reconcile database migration declarations
  idempotently within holistic reconciliation and render container configuration
  without gating on external public ingress integration.

### Modified Capabilities

<!-- None: existing routing and database SSL specifications remain unchanged -->

## Impact

- **Affected Code**:
  - `src/charm.py`: `_holistic_handler`, `_on_database_created`,
    `migration_needed`, `_on_run_migration_action`.
  - `src/utils.py`: `NOOP_CONDITIONS`.
  - Unit tests in `tests/unit/test_charm.py` and `tests/unit/test_actions.py`.
- **APIs & Relations**: No breaking changes to Juju relations or action
  parameters. Public ingress status continues to report
  `BlockedStatus("Missing integration public-ingress")` via
  `_on_collect_status`.
