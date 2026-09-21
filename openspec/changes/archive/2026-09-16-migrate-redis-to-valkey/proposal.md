---
title: "Proposal: Migrate Cache Integration from Redis to Valkey"
---

## Why

In line with Canonical's data platform roadmap and open-source infrastructure
strategy, managed caching services are transitioning from legacy Redis charms
(`redis-k8s`) to Canonical's Charmed Valkey operator (`valkey`, track `9/edge`). Valkey is
an open-source, high-performance in-memory key-value data store developed under
the Linux Foundation as a fork of Redis OSS 7.2.4.

Currently, the Ubuntu SSO operator relies on the legacy `redis` relation
interface provided by `charms.redis_k8s.v0.redis`. This legacy interface passes
unauthenticated endpoints over plaintext relation databags. Transitioning to
Canonical's modern `valkey_client` (v1) interface provides:

1. **Protocol & Wire Compatibility**: Complete byte-for-byte RESP2/RESP3 wire
   compatibility, allowing the Django application (`canonical/ubuntu-sso`) to
   continue using existing `redis-py` / `django-redis` caching layers without
   code restructuring or architectural rewrites.
2. **Secure Credentials & TLS via Juju Secrets**: Modern secret management
   (`secret-user`, `secret-tls`) ensuring database passwords and TLS
   certificates are not exposed in plaintext databags.
3. **Canonical Data Platform Alignment**: Seamless integration with the
   `valkey` Charmed Operator across all deployment topologies and
   Terraform bundles.

## What Changes

- **Metadata Integration Definition (`charmcraft.yaml`)**:
  - Update the `cache` requires endpoint from `interface: redis` to
    `interface: valkey_client`.
- **Vendored Charm Libraries**:
  - Vendor the official Canonical `valkey_client` interface library
    (or `charms.data_platform_libs.v0.data_interfaces` / `valkey_client`) via
    `charmcraft fetch-lib`.
  - Remove deprecated `charms.redis_k8s.v0.redis` library.
- **Integration Adapter Layer (`src/integrations.py`)**:
  - Implement `CacheConfig` to consume Valkey relation endpoints,
    credentials (username/password), and TLS parameters resolved from Juju
    secrets (retiring the redundant `CacheIntegration` wrapper to align with
    `DatabaseConfig`).
  - Construct fully qualified connection URLs (supporting both `redis://` and
    `rediss://` URI formats).
- **Charm Reconciler Lifecycle (`src/charm.py`)**:
  - Replace `RedisRequires` with `DatabaseRequires`.
  - Update custom event observers from `on.redis_relation_updated` to Valkey
    relation change events (`endpoints_changed`, `credentials_changed`,
    `relation_broken`).
  - Maintain `BlockedStatus` when the mandatory `cache` relation is missing or
    incomplete.
- **Django Settings Template (`templates/settings.py.j2`)**:
  - Render authenticated and TLS-enabled cache endpoint URLs into Django's
    `CACHES['default']['LOCATION']`.
- **Terraform Modules & Examples (`terraform/`, `examples/`)**:
  - Update `examples/tutorial/` and `examples/test/` to deploy `valkey`
    (channel `9/edge`) instead of `redis-k8s` and integrate the `cache` endpoint.
- **Unit & Integration Test Suites (`tests/`)**:
  - Update unit tests in `tests/unit/test_integrations.py`,
    `tests/unit/test_charm.py`, and `tests/unit/test_configs.py` to mock Valkey
    relation data and Juju secrets.
  - Update integration tests in `tests/integration/test_charm.py` to deploy
    `valkey` (channel `9/edge`) and verify end-to-end caching functionality.

## Capabilities

### New Capabilities

- `valkey-cache-integration`: Integrates Ubuntu SSO with Charmed Valkey
  (`valkey`) using the `valkey_client` interface, managing authenticated
  endpoints, Juju secret retrieval, dynamic URL rendering, and lifecycle
  reconciliation.

### Modified Capabilities

- None. (Replaces legacy unauthenticated Redis caching capability).

## Impact

- **Affected Code**: `charmcraft.yaml`, `src/charm.py`, `src/integrations.py`,
  `src/configs.py`, `src/constants.py`, `templates/settings.py.j2`.
- **Terraform & Examples**: `examples/tutorial/main.tf`,
  `examples/tutorial/integrations.tf`, `examples/tutorial/variables.tf`,
  `examples/test/main.tf`, `examples/test/integrations.tf`,
  `examples/test/variables.tf`.
- **Workload Compatibility (`canonical/ubuntu-sso`)**:
  - **No Django code changes required**: Valkey supports identical RESP2/RESP3
    commands (`GET`, `SET`, `SCAN`, `EVAL`, `FLUSHDB`, etc.). The existing
    `django-redis` backend connects cleanly using the rendered URL.
  - Optional future upgrade: Can adopt `valkey-py` / `django-valkey` for native
    `valkey://` schemes without touching core application logic.
- **Dependencies & Libraries**: `lib/charms/redis_k8s` replaced with Canonical
  `valkey_client` library.
