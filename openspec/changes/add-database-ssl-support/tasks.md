---
title: "Tasks: Database SSL Support"
---

## 1. Constants & Integration Adapters

- [x] 1.1 Add `DATABASE_CA_CERT_PATH` and `VALID_DB_SSLMODES` constants to `src/constants.py`
- [x] 1.2 Update `DatabaseConfig` in `src/integrations.py` to parse 3-state TLS (`True`, `False`, `None`) via inline `match` statement in `load()`
- [x] 1.3 Implement `DatabaseCACert` as a `ContainerFile` in `src/configs.py`
- [x] 1.4 Update `db_sslmode` description in `charmcraft.yaml` to detail opportunistic `prefer` default

## 2. Template, Validation & Orchestration

- [x] 2.1 Update `templates/settings.py.j2` using sequential `{% if %}` / `{% elif %}` to configure `prefer` for unannounced TLS and `disable` for explicit TLS off
- [x] 2.2 Add `DatabaseCACert.from_sources(database_config)` to
  `UbuntuSSOCharm.config_files` in `src/charm.py`
- [x] 2.3 Implement `db_sslmode_is_valid()` in `src/utils.py` and enforce `BlockedStatus` on invalid `db_sslmode` in `src/charm.py`

## 3. Testing & Verification

- [x] 3.1 Add unit tests in `tests/unit/test_integrations.py` covering
  `DatabaseConfig` with enabled, disabled, and unannounced TLS
- [x] 3.2 Add unit tests in `tests/unit/test_configs.py` covering
  `prefer` default on unannounced TLS and `disable` on explicit TLS off
- [x] 3.3 Update unit tests in `tests/unit/test_charm.py` to verify CA
  certificate delivery in the reconcile cycle and `db_sslmode` status validation
- [x] 3.4 Run `tox` to verify formatting, linting, and unit test pass rates
