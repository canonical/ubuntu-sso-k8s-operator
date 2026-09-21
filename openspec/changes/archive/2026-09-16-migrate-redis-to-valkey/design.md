---
title: "Design: Migrate Cache Integration from Redis to Valkey"
---

## Context

The Ubuntu SSO operator orchestrates the Django-based Canonical SSO service on
Kubernetes. A distributed cache is required for session caching, rate limiting,
OpenID/OAuth state tracking, and view caching.

Historically, the charm integrated with `redis-k8s` via the legacy `redis`
interface (`charms.redis_k8s.v0.redis.RedisRequires`), extracting `requirer.url`
(e.g., `redis://<host>:6379`) and rendering it into
`CACHES['default']['LOCATION']` in `templates/settings.py.j2`.

With Canonical's transition to Valkey (`valkey`, channel `9/edge`), database relations use the
modern `valkey_client` (v1) interface standard. This design details the
architectural migration from the legacy Redis interface to Charmed Valkey,
analyzing workload compatibility, authentication, and testing.

## Goals

- Replace the legacy `redis` interface with Canonical's `valkey_client` (v1)
  relation interface.
- Support secure authentication (username/password) and TLS parameters provided
  via Juju Secrets (`secret-user`, `secret-tls`).
- Ensure 100% backward and forward compatibility with the
  `canonical/ubuntu-sso` Django workload without requiring code refactoring or
  architectural changes.
- Seamlessly integrate with the charm's holistic reconciliation architecture
  (`_holistic_handler`), status collection, and container configuration sinks.
- Update Terraform modules (`examples/tutorial/`, `examples/test/`) and
  test suites (`tests/unit/`, `tests/integration/`) to target `valkey` (channel `9/edge`).

## Non-Goals

- Refactoring the Django application code in `canonical/ubuntu-sso` (Valkey's
  RESP2/RESP3 wire compatibility allows `django-redis` and `redis-py` to work
  as-is).
- Supporting multi-cluster Valkey partitioning inside a single relation
  (Ubuntu SSO requires a single primary cache cluster).

## Decisions

### 1. Adopt `valkey_client` (v1) Interface via `dpcharmlibs-interfaces`

- **Decision**: Update `charmcraft.yaml` to declare `interface: valkey_client`
  under the `cache` requires endpoint, add `dpcharmlibs-interfaces>=1.0.2` to
  `pyproject.toml`, and consume `ResourceRequirerEventHandler` with
  `requests=[RequirerCommonModel(resource="*")]` and
  `response_model=ValkeyResponseModel`.
- **Rationale**: `dpcharmlibs-interfaces` is Canonical's official Python package
  providing typed Pydantic V1 data contracts and event handlers for Data Platform
  integrations (`valkey_client`). By explicitly requesting `resource="*"`, the
  requirer avoids ACL key restrictions (which restrict keys to a specific database name)
  and grants the Django application full key permissions across the keyspace.
- **Alternatives Considered**:
  - *Using legacy `DatabaseRequires(..., database_name="sso_cache")`*: Causes
    Valkey to generate ACL rules restricting access strictly to key `sso_cache`
    (`~sso_cache &sso_cache`), causing `NOPERM` failures when Django reads or writes
    arbitrary session and cache keys.
  - *Retaining legacy `redis` interface*: Does not work with `valkey` and
    lacks modern Juju Secrets credential security.
  - *Custom ad-hoc relation databag handling*: Violates Canonical charm
    standards and creates maintenance overhead.

### 2. Zero-Restructure Workload Compatibility for `canonical/ubuntu-sso`

- **Decision**: Render standard connection URLs into `settings.py.j2`
  (`redis://:<password>@<host>:<port>/0` or `rediss://...` when TLS is enabled)
  consumed directly by `django-redis` / `django.core.cache.backends.redis.RedisCache`.
- **Rationale**:
  - Valkey is a fork of Redis OSS 7.2.4 and maintains full wire compatibility
    with Redis clients.
  - Standard Python libraries like `redis-py` (used by `django-redis` and
    Django's built-in `RedisCache`) execute commands (`GET`, `SET`, `DEL`,
    `AUTH`) seamlessly against Valkey instances.
  - Avoids code changes, regression risks, and version locking in the upstream
    workload container.
- **Alternatives Considered**:
  - *Migrating workload container to native valkey Python client*:
    Unnecessary risk and work given RESP compatibility; delays charm readiness.

### 3. Juju Secrets for Valkey Credentials and TLS

- **Decision**: Support both direct databag credentials and Juju Secret URI
  references (`secret-user`, `secret-tls`) via `ops.model.Model.get_secret`.
- **Rationale**: Production deployments with Canonical's `valkey_client`
  interface protect usernames, passwords, and TLS certificates inside Juju
  secrets rather than plain relation databags.
- **Alternatives Considered**:
  - Plaintext databags only: Insecure and incompatible with modern Canonical
    data platform security standards.

### 4. Direct Reconciler Loading via `CacheConfig`

- **Decision**: Implement `CacheConfig` directly as a `ServiceConfigSource`,
  invoking `CacheConfig.load(requirer)` in `UbuntuSSOCharm.config_files`
  without an intermediate wrapper, precisely mirroring `DatabaseConfig.load()`.
- **Rationale**: Eliminating the redundant `CacheIntegration` wrapper
  flattens the architecture, enforces single-responsibility per class, and
  aligns cache configuration loading directly with existing database and ingress
  patterns.
- **Alternatives Considered**:
  - Retain `CacheIntegration` wrapper: Creates redundant indirection since
    `CacheConfig` already satisfies `ServiceConfigSource` directly.
  - Direct relation parsing inside `charm.py`: Violates encapsulation and
    makes unit testing harder.

### 5. Update Terraform Examples and Test Automation to `valkey` (Channel `9/edge`)

- **Decision**:
  - Replace `redis-k8s` application resources with `valkey` (channel `9/edge`) in
    `examples/tutorial/` and `examples/test/`.
  - Update integration tests in `tests/integration/` to deploy `valkey` (channel
    `9/edge`) and integrate with `cache`.
- **Rationale**: Ensures documentation, example deployments, and continuous
  integration test suites test the actual target deployment environment.

## Architecture & Data Flow

```text
+-------------------------------------------------------------------+
| Juju Relation (interface: 'valkey_client', endpoint: 'cache')     |
+-------------------------------------------------------------------+
                                │
                                ▼
         `ResourceRequirerEventHandler` (dpcharmlibs.interfaces)
             requests: [RequirerCommonModel(resource="*")]
                 response_model: ValkeyResponseModel
                                │ Emits relation change events:
                                │ - resource_created
                                │ - endpoints_changed
                                │ - read_only_endpoints_changed
                                │ - authentication_updated
                                ▼
                      `src/charm.py:UbuntuSSOCharm`
                `_holistic_handler()` triggers reconcile
                                │
                                ▼
               `src/integrations.py:CacheConfig.load()`
       Builds URL: `redis://:password@endpoint:port` (or rediss://)
                                │
                                ▼
             `src/configs.py:ConfigFile.from_sources()`
                                │ Passes `cache_location`
                                ▼
                   `templates/settings.py.j2`
          `CACHES['default']['LOCATION'] = ["{{ cache_location }}"]`
                                │
                                ▼
            Pebble pushes to `/app/django_project/settings.py`
```

## Risks and Trade-offs

- **[Risk] Password Special Characters in URI**: Passwords generated by Juju
  Secrets might contain URL-reserved characters (e.g., `@`, `:`, `/`).
  - *Mitigation*: URL-encode username and password components using
    `urllib.parse.quote_plus` when constructing the connection string in
    `CacheConfig`.
- **[Risk] TLS Certificate Verification**: If Valkey enforces TLS with a
  custom CA, client libraries must verify the server certificate.
  - *Mitigation*: Pass `rediss://` scheme and configure SSL certificate bundle
    if required, matching the pattern established for PostgreSQL TLS in
    `DatabaseCACert`.
- **[Risk] Requirer Availability During Bootstrap**: During initial relation
  negotiation, secrets or endpoints may momentarily be unpopulated.
  - *Mitigation*: The charm holds `BlockedStatus("Waiting for cache relation")`
    until valid endpoints and credentials are fully resolved, preventing
    invalid Django configuration generation.
