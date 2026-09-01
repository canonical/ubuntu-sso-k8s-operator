---
title: "Proposal: Add Database SSL Support"
---

## Why

When the PostgreSQL database charm enables SSL/TLS, client applications must
establish secure, encrypted connections and verify the database server's
certificate using the provided CA certificate. Currently, the Ubuntu SSO charm
ignores the `tls` and `tls-ca` relation databag fields from the PostgreSQL
integration, leaving database connections unencrypted or unverified. Adding
database SSL/TLS support ensures encrypted database communications in production
environments and seamless interoperability with TLS-enabled PostgreSQL charms.

## What Changes

- Extract `tls` and `tls-ca` certificate data from the database relation data in
  `DatabaseConfig`, distinguishing between explicitly enabled (`True`),
  explicitly disabled (`False`), and unannounced (`None`) TLS states.
- Introduce a `DatabaseCACert` container file sink to inject the database Root
  CA certificate into the workload container filesystem when TLS is enabled.
- Add a `db_sslmode` charm configuration option in `charmcraft.yaml` to allow
  operators to override the PostgreSQL `sslmode` (defaulting to empty string for
  relation auto-detection).
- Update `templates/settings.py.j2` to configure `OPTIONS['sslmode']` and
  `OPTIONS['sslrootcert']` on Django's `default` and `replica` databases based
  on `db_sslmode` override or database relation TLS state (defaulting to
  `prefer` for unannounced TLS to maintain opportunistic encryption, and
  `disable` only when explicitly requested).
- Wire `DatabaseCACert` into the charm's holistic reconcile cycle via
  `UbuntuSSOCharm.config_files`, and validate `db_sslmode` during status checks.

## Capabilities

### New Capabilities

- `database-ssl-support`: Manages secure SSL/TLS database connections between
  Ubuntu SSO and PostgreSQL, including dynamic CA certificate delivery,
  `sslmode` user configuration override, auto-negotiation, and non-SSL fallback
  handling.

### Modified Capabilities

None.

## Impact

- **Affected Code**: `charmcraft.yaml`, `src/constants.py`,
  `src/integrations.py`, `src/configs.py`, `src/utils.py`, `src/charm.py`,
  `templates/settings.py.j2`.
- **Unit & Integration Tests**: Unit test suites (`test_integrations.py`,
  `test_configs.py`, `test_charm.py`) updated to cover TLS enabled and
  disabled database relations as well as `db_sslmode` overrides and validation.
- **Dependencies & APIs**: Utilizes existing
  `charms.data_platform_libs.v0.data_interfaces` relation databag fields
  (`tls`, `tls-ca`); no external library version changes required.
