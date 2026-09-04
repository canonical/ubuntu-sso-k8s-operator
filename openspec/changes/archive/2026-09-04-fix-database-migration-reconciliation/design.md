# Design: Database Migration Reconciliation & Ingress Decoupling

## Context

Ubuntu SSO Operator configures and runs a Django workload. Database
connectivity and environment configurations are pushed to
`/app/django_project/settings.py` inside the container via
`PebbleService.plan`.

In the current implementation:

1. `NOOP_CONDITIONS` in `src/utils.py` gates `_holistic_handler` on
   `public_ingress_integration_exists`.
2. Initial deployment occurs before ingress is related, causing
   `_holistic_handler` to skip writing `settings.py`.
3. `_on_database_created` proceeds to run `self._cli.migrate()`, which fails
   because Django falls back to default socket settings
   (`/dev/shm/pg_sso/.s.PGSQL.5432`).
4. Procedural migration in `_on_database_created` violates the holistic
   reconciliation principle: failures cannot be retried across other lifecycle
   events, leadership handover is unhandled, and version upgrades miss
   migrations.
5. `UbuntuSSOCharm.migration_needed` returns `True` even when no database
   relation exists due to empty string key comparison against workload version.

## Goals / Non-Goals

**Goals:**

- Decouple configuration file delivery from public ingress integration by
  removing `public_ingress_integration_exists` from `NOOP_CONDITIONS`.
- Implement declarative migration reconciliation inside `_holistic_handler`
  after container configuration is synced.
- Simplify `_on_database_created` to delegate directly to
  `_holistic_handler(event)`.
- Harden `migration_needed` to check `database_resource_is_created(self)` and
  non-empty `migration_version`.
- Harden `_on_run_migration_action` to ensure container configuration is synced
  via `_pebble_service.plan` and database readiness is verified.

**Non-Goals:**

- Altering the public routing path matching logic or ingress relation
  interfaces.
- Changing Django migration commands or underlying schema migrations.
- Modifying how `PublicIngressIntegration` provides fallback values.

## Decisions

### Decision 1: Remove `public_ingress_integration_exists` from `NOOP_CONDITIONS`

- **Choice**: Remove `public_ingress_integration_exists` from `NOOP_CONDITIONS`
  in `src/utils.py`.
- **Rationale**: `PublicIngressIntegration` already has complete fallback
  definitions (`hostnames` defaulting to `<app>.<model>.svc.cluster.local` and
  `SSO_ROOT_URL` defaulting to `http://<app>.<model>.svc.cluster.local:8000`).
  Pushing configuration as soon as database and secrets are ready allows Django
  commands (including `migrate`) to run with valid database credentials.
  `_on_collect_status` still reports
  `BlockedStatus("Missing integration public-ingress")` to block charm status
  until external routing is available.
- **Alternatives Considered**:
  - *Keep in `NOOP_CONDITIONS` and push config ad-hoc in `_on_database_created`*:
    Violates the single reconcile path and leads to duplicated configuration
    push logic.

### Decision 2: Reconcile Database Migration inside `_holistic_handler`

- **Choice**: In `src/charm.py`, invoke migration reconciliation in
  `_holistic_handler` immediately after
  `_pebble_service.plan(self._pebble_layer, *self.config_files)`.

  ```python
  if self.migration_needed:
      if not self.unit.is_leader():
          logger.info("Unit does not have leadership. Wait for leader unit to run the migration.")
          return

      try:
          self._cli.migrate()
      except MigrationError:
          logger.error(
              "Auto migration job failed. Please use the run-migration Juju action to run the migration manually"
          )
          return

      migration_version = DatabaseConfig.load(self.database_requirer).migration_version
      self.peer_data[migration_version] = self._workload_service.version
  ```

- **Rationale**:
  - Follows the holistic reconciliation model (`AGENTS.ARCHITECTURE.md`): any
    event (`pebble_ready`, `config_changed`, `leader_elected`,
    `database_created`, `update_status`) that notices a migration is needed
    will reconcile it.
  - Idempotent and self-healing: transient migration failures are automatically
    retried on subsequent events.
  - Supports workload version upgrades: when a new workload version is
    detected, `migration_needed` becomes `True` and migrations run
    automatically without requiring relation events.
- **Alternatives Considered**:
  - *Keep migration procedural in `_on_database_created`*: Fragile; misses
    retries on upgrade or leadership handover.

### Decision 3: Harden `migration_needed` Predicate

- **Choice**: Update `migration_needed` in `src/charm.py`:

  ```python
  @property
  def migration_needed(self) -> bool:
      if not peer_integration_exists(self):
          return False

      if not container_connectivity(self):
          return False

      if not database_resource_is_created(self):
          return False

      database_config = DatabaseConfig.load(self.database_requirer)
      if not database_config.migration_version:
          return False

      return self.peer_data[database_config.migration_version] != self._workload_service.version
  ```

- **Rationale**: Prevents false-positive
  `WaitingStatus("Waiting for database migration")` when database integration is
  absent or database credentials have not yet been generated.

### Decision 4: Sync Configuration and Validate Database in `_on_run_migration_action`

- **Choice**: In `_on_run_migration_action`:
  - Check `database_resource_is_created(self)` and fail early with
    `"Database resource is not created yet"`.
  - Call `self._pebble_service.plan(self._pebble_layer, *self.config_files)`
    prior to `self._cli.migrate(timeout=timeout)`.
- **Rationale**: Guarantees that invoking the action manually always operates on
  the latest rendered configuration files and fails clearly if database
  relations are missing.

## Risks / Trade-offs

- **[Risk] Workload service starting before database migration completes
  during initial deployment**:
  - *Mitigation*: Pebble plan writes `settings.py` and starts the service. In
    Django, importing models on WSGI startup does not execute database queries.
    If early HTTP requests arrive before migration finishes, they receive
    standard error responses; `_on_collect_status` keeps unit status in
    `WaitingStatus` until migration finishes and `ActiveStatus` is attained.
- **[Risk] Non-leader unit status while leader is migrating**:
  - *Mitigation*: Non-leader unit sees `migration_needed == True` and
    `_on_collect_status` reports
    `WaitingStatus("Waiting for leader unit to run the migration")`. As soon as
    leader writes to `peer_data`, non-leader receives `peer_relation_changed`,
    re-evaluates `migration_needed` to `False`, and transitions to
    `ActiveStatus`.
