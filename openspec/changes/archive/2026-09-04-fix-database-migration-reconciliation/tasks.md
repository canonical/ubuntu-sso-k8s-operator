# Tasks: Fix Database Migration Reconciliation

## 1. Readiness Conditions & Predicates

- [x] 1.1 Remove `public_ingress_integration_exists` from `NOOP_CONDITIONS` in
  `src/utils.py`
- [x] 1.2 Update `UbuntuSSOCharm.migration_needed` property in `src/charm.py` to
  verify `database_resource_is_created(self)` and non-empty `migration_version`

## 2. Holistic Migration Reconciliation & Handlers

- [x] 2.1 Reconcile database migration in `_holistic_handler` in `src/charm.py`
  when `self.migration_needed` is true on leader unit
- [x] 2.2 Simplify `_on_database_created` in `src/charm.py` to delegate to
  `self._holistic_handler(event)`
- [x] 2.3 Update `_on_run_migration_action` in `src/charm.py` to check database
  resource creation and sync configuration files via `_pebble_service.plan(...)`
  before CLI execution

## 3. Unit Tests & Verification

- [x] 3.1 Update unit tests in `tests/unit/test_charm.py` covering holistic
  migration reconciliation, non-leader waiting, and `NOOP_CONDITIONS` without
  public ingress
- [x] 3.2 Update unit tests in `tests/unit/test_actions.py` for `run-migration`
  action config planning and database resource validation
- [x] 3.3 Run `tox` test suite to verify code formatting, linting, and unit tests
