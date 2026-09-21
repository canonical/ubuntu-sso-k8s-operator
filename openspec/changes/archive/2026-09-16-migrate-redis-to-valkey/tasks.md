---
title: "Tasks: Migrate Cache Integration from Redis to Valkey"
---

## 1. Metadata & Charmlib Updates

- [x] 1.1 Update `charmcraft.yaml` `cache` requires endpoint from
  `interface: redis` to `interface: valkey_client`
- [x] 1.2 Add `dpcharmlibs-interfaces>=1.0.2` dependency to `pyproject.toml`
  and update `uv.lock`
- [x] 1.3 Remove deprecated `lib/charms/redis_k8s/`

## 2. Charm Integration & Reconciler

- [x] 2.1 Implement `CacheConfig` in `src/integrations.py` to consume
  `valkey_client` endpoints, credentials, and TLS parameters via
  `ResourceRequirerEventHandler[ValkeyResponseModel]`
- [x] 2.2 Update `src/charm.py` to initialize `ResourceRequirerEventHandler` with
  `RequirerCommonModel(resource="*")` to grant full keyspace access, bind
  Valkey relation event handlers (`resource_created`, `endpoints_changed`,
  `read_only_endpoints_changed`, `authentication_updated`, `relation_broken`),
  and remove `RedisRelationCharmEvents`
- [x] 2.3 Verify `src/utils.py` and `src/configs.py` correctly handle
  `cache_location` generation and status evaluation

## 3. Templates & Workload Configuration

- [x] 3.1 Verify `templates/settings.py.j2` renders authenticated and
  TLS-enabled `CACHES['default']['LOCATION']` strings
- [x] 3.2 Verify Django workload compatibility with `redis-py` / `django-redis`
  and URL encoding for special characters

## 4. Terraform Modules & Examples

- [x] 4.1 Update `examples/tutorial/` (main.tf, integrations.tf, variables.tf)
  to deploy `valkey` (channel `9/edge`) and integrate with `cache`
- [x] 4.2 Update `examples/test/` (main.tf, integrations.tf, variables.tf)
  to deploy `valkey` (channel `9/edge`) and integrate with `cache`

## 5. Testing & Verification

- [x] 5.1 Update unit test fixtures in `tests/unit/conftest.py` for
  `cache_integration` with `valkey_client` interface and secret databags
- [x] 5.2 Update unit tests in `tests/unit/test_integrations.py`,
  `tests/unit/test_charm.py`, and `tests/unit/test_configs.py`
- [x] 5.3 Update integration test suite in `tests/integration/` to deploy
  `valkey` (channel `9/edge`)
- [x] 5.4 Run `tox` test matrix (fmt, lint, unit) to verify complete pass
