# database-ssl-support Specification

## Purpose

Manage secure SSL/TLS database connections between Ubuntu SSO and PostgreSQL, including dynamic CA certificate delivery, `sslmode` user configuration override, auto-negotiation, and non-SSL fallback handling.

## Requirements

### Requirement: Database TLS Data Extraction

The charm SHALL extract TLS status and TLS CA certificate from the database relation databag when provided by the PostgreSQL charm.

#### Scenario: TLS enabled in database relation

- **WHEN** the database relation databag contains `tls` set to `"True"` (or `"enabled"`, `"1"`) or contains non-empty `tls-ca`
- **THEN** `DatabaseConfig` parses `tls_enabled` as `True` and extracts the `tls_ca` certificate content

#### Scenario: TLS explicitly disabled in database relation

- **WHEN** the database relation databag contains `tls` set to `"False"`, `"disabled"`, or `"0"` and has no `tls-ca`
- **THEN** `DatabaseConfig` parses `tls_enabled` as `False` and `tls_ca` as empty string

#### Scenario: TLS unannounced in database relation

- **WHEN** the database relation databag contains neither `tls` nor `tls-ca`
- **THEN** `DatabaseConfig` parses `tls_enabled` as `None` and `tls_ca` as empty string

### Requirement: Database CA Certificate Delivery

The charm SHALL deliver the database Root CA certificate into the workload container filesystem when TLS is enabled.

#### Scenario: CA certificate written to container

- **WHEN** `DatabaseConfig` has non-empty `tls_ca`
- **THEN** `DatabaseCACert` pushes the certificate content to `/etc/postgresql/ca.pem` in the workload container filesystem

#### Scenario: No CA certificate pushed when TLS is disabled or unannounced

- **WHEN** `DatabaseConfig` has empty `tls_ca`
- **THEN** `DatabaseCACert` does not push certificate data or provides empty content without triggering errors

### Requirement: Database SSL Mode Configuration Override

The charm SHALL provide a `db_sslmode` configuration option allowing operators to explicitly set the PostgreSQL `sslmode` parameter.

#### Scenario: User configures valid sslmode override

- **WHEN** the operator sets `db_sslmode` to a valid mode (e.g. `'verify-full'`, `'require'`, `'prefer'`, `'allow'`, `'disable'`)
- **THEN** Django settings use the configured `db_sslmode` value, and attach `sslrootcert` if `tls-ca` is provided and `db_sslmode` is not in (`'disable'`, `'allow'`)

#### Scenario: Operator configures invalid sslmode

- **WHEN** the operator sets `db_sslmode` to an unsupported value (e.g. `'invalid'`)
- **THEN** the charm enters `BlockedStatus` and skips reconciliation until a valid `db_sslmode` is provided

### Requirement: Django Database SSL Configuration

The charm SHALL render Django database settings with SSL options matching the active database TLS configuration and user override.

#### Scenario: Settings rendered with SSL enabled and CA provided (default auto-detection)

- **WHEN** `db_sslmode` is empty and database TLS is enabled with a CA certificate
- **THEN** `templates/settings.py.j2` sets `DATABASES['default']['OPTIONS']['sslmode']` and `DATABASES['replica']['OPTIONS']['sslmode']` to `'verify-ca'`, and sets `'sslrootcert'` to `/etc/postgresql/ca.pem`

#### Scenario: Settings rendered with SSL enabled without CA (default auto-detection)

- **WHEN** `db_sslmode` is empty and database TLS is enabled without a CA certificate
- **THEN** `templates/settings.py.j2` sets `DATABASES['default']['OPTIONS']['sslmode']` and `DATABASES['replica']['OPTIONS']['sslmode']` to `'require'` without configuring `'sslrootcert'`

#### Scenario: Settings rendered with SSL explicitly disabled (default auto-detection)

- **WHEN** `db_sslmode` is empty and database TLS is explicitly reported as disabled
- **THEN** `templates/settings.py.j2` sets `DATABASES['default']['OPTIONS']['sslmode']` and `DATABASES['replica']['OPTIONS']['sslmode']` to `'disable'` without configuring `'sslrootcert'`

#### Scenario: Settings rendered with unannounced TLS (default auto-detection)

- **WHEN** `db_sslmode` is empty and database TLS status is unannounced
- **THEN** `templates/settings.py.j2` sets `DATABASES['default']['OPTIONS']['sslmode']` and `DATABASES['replica']['OPTIONS']['sslmode']` to `'prefer'` without configuring `'sslrootcert'`, preserving opportunistic TLS
