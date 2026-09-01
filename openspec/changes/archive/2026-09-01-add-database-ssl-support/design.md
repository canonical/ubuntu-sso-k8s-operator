---
title: "Design: Database SSL Support"
---

## Context

The Ubuntu SSO charm integrates with PostgreSQL using the `postgresql_client`
relation interface via
`charms.data_platform_libs.v0.data_interfaces.DatabaseRequires`. When the
PostgreSQL charm has TLS enabled (e.g. through a relation to
`self-signed-certificates`), it publishes `tls: "True"` and the PEM-encoded
Root CA certificate in `tls-ca`.

Currently, `DatabaseConfig.load()` in `src/integrations.py` only extracts
connection endpoints and credentials, ignoring TLS information. The Django
settings template (`templates/settings.py.j2`) sets database connection
parameters without `OPTIONS`, resulting in unencrypted or unverified
connections.

## Goals

- Dynamically detect whether PostgreSQL relation has TLS enabled and extract the
  `tls-ca` certificate.
- Deliver the database Root CA certificate to `/etc/postgresql/ca.pem` inside
  the workload container via a `ContainerFile` abstraction.
- Configure Django database `OPTIONS` with `sslmode='verify-ca'` (or `require`)
  and `sslrootcert='/etc/postgresql/ca.pem'` when TLS is active.
- Explicitly configure `sslmode='disable'` when TLS is not enabled.
- Adhere strictly to the charm's layered architecture and holistic
  reconciliation loop.

## Non-Goals

- Client certificate (mTLS) authentication (the charm authenticates using
  username/password over encrypted TLS).
- Manual CA configuration via user-facing charm config (certificates are
  automatically negotiated via the database relation).

## Decisions

### 1. Represent the database CA certificate as a `ContainerFile` in `src/configs.py`

- **Decision**: Create a `DatabaseCACert` class implementing the
  `ContainerFile` protocol.
- **Rationale**: Aligns with the project's source-to-sink architecture
  (`AGENTS.ARCHITECTURE.md`). `PebbleService.plan()` automatically compares
  current container file state with desired state, pushes changes, and triggers
  service restarts without bespoke event handler branching.
- **Alternatives Considered**: Ad-hoc `container.push()` inside
  `_on_database_changed` (violates holistic reconciliation and encapsulation
  rules).

### 2. Store CA certificate at `/etc/postgresql/ca.pem`

- **Decision**: Use `DATABASE_CA_CERT_PATH = PurePath("/etc/postgresql/ca.pem")`
  defined in `src/constants.py`.
- **Rationale**: Follows standard system path conventions and mirrors the
  existing `/etc/google_saml_cert.pem` pattern in `src/configs.py`.
- **Alternatives Considered**: Placing the certificate in
  `/app/django_project/` (mixes runtime secrets/certificates with application
  source files).

### 3. Use `sslmode: 'verify-ca'` when CA certificate is present

- **Decision**: Configure `sslmode: 'verify-ca'` and `sslrootcert:
  '/etc/postgresql/ca.pem'` in `templates/settings.py.j2` when TLS is enabled
  and CA is provided.
- **Rationale**: `verify-ca` enforces certificate verification against the
  relation's CA while avoiding certificate SAN / hostname mismatch issues in K8s
  internal DNS topologies that can occur with `verify-full`.
- **Alternatives Considered**:
  - `require`: Does not verify server identity against the CA.
  - `verify-full`: May fail if PostgreSQL certificate SAN does not strictly
    match the endpoint address used by the requirer.

### 4. Provide `db_sslmode` charm configuration for explicit overrides

- **Decision**: Add a `db_sslmode` string option in `charmcraft.yaml`
  (defaulting to `""`), validate it against `VALID_DB_SSLMODES` during charm
  status collection, and resolve it cleanly in `templates/settings.py.j2` using
  sequential `{% if %}` / `{% elif %}` blocks.
- **Rationale**: Keeps Python data structures simple while giving operators full
  control to override the connection mode (e.g., `verify-full` for strict
  hostname checking or `prefer` for migrations) without breaking zero-touch
  automation when left empty.
- **Alternatives Considered**:
  - Complex Python pre-resolution: Adds extra intermediate structures; keeping
    the sequential branching in the Jinja2 template is cleaner and transparent.

### 5. Preserve opportunistic TLS (`sslmode='prefer'`) when TLS is unannounced

- **Decision**: Represent relation TLS status as a three-state value
  (`True`, `False`, `None`) parsed inline in `DatabaseConfig.load()`. When
  `tls_enabled` is `None` (unannounced by database provider), the template
  resolves `sslmode` to `'prefer'` (PostgreSQL client default) instead of
  `'disable'`.
- **Rationale**: Prevents a silent plaintext confidentiality regression on
  upgrades or with older database charms that don't publish `tls` databag
  keys. `disable` is only set when the provider explicitly announces TLS is off.
- **Alternatives Considered**:
  - Defaulting unannounced relations to `disable`: Regresses security by actively
    preventing opportunistic SSL negotiation with TLS-capable PostgreSQL servers.

## Risks and Trade-offs

- **[Risk] Certificate Rotation**: PostgreSQL CA or server certificates may be
  rotated at runtime.
  - *Mitigation*: Any relation databag or secret change triggers
    `_holistic_handler()`. `DatabaseConfig` re-reads the updated databag,
    `DatabaseCACert` updates `/etc/postgresql/ca.pem`, and `PebbleService`
    restarts the workload.
- **[Risk] Empty CA Certificate on TLS enabled**: A TLS-enabled DB may not
  provide a custom CA if using a public CA.
  - *Mitigation*: If `db_tls_enabled` is true but `db_tls_ca` is empty, the
    template sets `sslmode='require'` without `sslrootcert`, maintaining
    encryption without pointing to an empty path.
- **[Risk] Invalid user-provided `db_sslmode`**: Operator might set an invalid
  sslmode string.
  - *Mitigation*: Validated by `db_sslmode_is_valid()` in `src/utils.py`, putting
    the unit in `BlockedStatus` and preventing execution until corrected.
- **[Risk] Silent plaintext downgrade on unannounced TLS**: Older or external
  database relations may not announce TLS fields in the databag.
  - *Mitigation*: Unannounced TLS resolves to `prefer` (PostgreSQL client
    standard), maintaining opportunistic encryption.
