# Tasks: add-istio-ingress-route

## 1. Dependencies and Metadata

- [x] 1.1 Add `charmlibs-interfaces-istio-ingress-route>=1.0.2,<2` to
  `dependencies` in `pyproject.toml` and update `uv.lock` (`uv lock`).
- [x] 1.2 Update `charmcraft.yaml` `requires`: change
  `public-ingress.optional` to `true`, and add `public-route` and
  `internal-route` with `interface: istio_ingress_route`, `limit: 1`, and
  `optional: true`.
- [x] 1.3 Add `PUBLIC_ROUTE_INTEGRATION_NAME = "public-route"` and
  `INTERNAL_ROUTE_INTEGRATION_NAME = "internal-route"` to `src/constants.py`.

## 2. Gating and Condition Predicates

- [x] 2.1 Add `public_route_integration_exists` and
  `internal_route_integration_exists` predicates in `src/utils.py`.
- [x] 2.2 Add mutual-exclusion helper predicates
  (`no_conflicting_public_ingress` and `no_conflicting_internal_ingress` or
  equivalent) in `src/utils.py` and include conflict gating in
  `NOOP_CONDITIONS` so conflicting public integrations skip reconciliation.

## 3. Route Adapters and Facades (`src/integrations.py`)

- [x] 3.1 Implement `PublicRouteIntegration` wrapping
  `IstioIngressRouteRequirer`, building `IstioIngressRouteConfig` with
  TLS-aware `Listener` (`443` when `tls_enabled` else `80`), one `HTTPRoute`
  per path matcher targeting `BackendRef(service=app, port=8000)`,
  leader-guarded `sync_routes()`, `to_service_configs()` (`hostnames`), and
  `to_env_vars()` (`SSO_ROOT_URL` with cluster-local fallback).
- [x] 3.2 Implement `InternalRouteIntegration` wrapping
  `IstioIngressRouteRequirer`, building `IstioIngressRouteConfig` with
  TLS-aware `Listener`, two `HTTPRoute` entries matching `PathPrefix("/admin")`
  and `PathPrefix("/assets")` targeting `BackendRef(service=app, port=8000)`,
  leader-guarded `sync_routes()`, and `to_service_configs()`
  (`admin_hostnames`) with no `to_env_vars()` contribution.
- [x] 3.3 Implement `PublicEndpointIntegration` and `InternalEndpointIntegration`
  facades selecting the active source (`ingress` vs `route`) to satisfy
  `ServiceConfigSource` / `EnvVarConvertible` cleanly without `ChainMap`
  shadowing.

## 4. Orchestration and Terraform

- [x] 4.1 Wire `public_route_requirer`, `internal_route_requirer`,
  `PublicEndpointIntegration`, and `InternalEndpointIntegration` in
  `UbuntuSSOCharm.__init__` (`src/charm.py`), and observe `relation_joined`
  and `requirer.on.ready` on both `public-route` and `internal-route`.
- [x] 4.2 Update `UbuntuSSOCharm._pebble_layer`, `config_files`,
  `_on_collect_status` (missing public ingress and mutual-exclusion
  `BlockedStatus` for public and internal pairs), and `_holistic_handler`
  (call `sync_routes()` in the Deliver step).
- [x] 4.3 Add `public-route = "public-route"` and
  `internal-route = "internal-route"` to `output "requires"` in
  `terraform/outputs.tf` and verify Terraform formatting.

## 5. Tests and Verification

- [x] 5.1 Add unit tests in `tests/unit/test_integrations.py` covering
  `PublicRouteIntegration`, `InternalRouteIntegration`,
  `PublicEndpointIntegration`, `InternalEndpointIntegration`, all required
  `public-route` paths, exclusion of `/admin` and `/preflight` from
  `public-route`, `/admin` and `/assets` scoping on `internal-route`, TLS port
  switching (`80` vs `443`), leader guard, and fallback `SSO_ROOT_URL`.
- [x] 5.2 Add unit tests in `tests/unit/test_charm.py` covering `relation_joined`
  and `ready` event handling, post-gate `sync_routes()` delivery, missing
  public integration `BlockedStatus`, mutually exclusive public/internal
  `BlockedStatus`, and `SSO_ROOT_URL` / `ALLOWED_HOSTS` rendering.
- [x] 5.3 Run `tox` (fmt, lint, unit) and verify zero errors, formatting
  issues, or regressions.
