# Implementation Tasks

## 1. Charm metadata and constants

- [x] 1.1 Add the `internal-route` requires endpoint in `charmcraft.yaml`
  (`interface: traefik_route`, `limit: 1`, `optional: true`).
- [x] 1.2 Add `INTERNAL_ROUTE_INTEGRATION_NAME = "internal-route"` to
  `src/constants.py`.

## 2. Traefik configuration template

- [x] 2.1 Create `templates/internal-route.j2` rendering a Traefik JSON
  config with two routers (`web` and `websecure` entry points), both using
  ``PathPrefix(`/admin`)``, and a single service pointing to
  `http://<app>.<model>.svc.cluster.local:<port>`.
- [x] 2.2 Use distinct router/service identifiers (e.g.,
  `juju-{identifier}-admin-router`, `juju-{identifier}-admin-service`) to
  avoid name collisions with public-route output.

## 3. Integration class

- [x] 3.1 Add `InternalRouteIntegration` to `src/integrations.py` modelled on
  `PublicRouteIntegration` (constructor takes a `TraefikRouteRequirer`).
- [x] 3.2 Implement `url` property returning the requirer's
  `scheme://external_host` or `""` when no external host is set.
- [x] 3.3 Implement `config` property that renders
  `templates/internal-route.j2` with `model`, `app`, `port`, and
  `external_host`, and returns `{}` when `url` is empty.
- [x] 3.4 Do NOT implement `to_env_vars` or `to_service_configs` (per spec:
  no contribution to workload config/env).

## 4. Charm wiring

- [x] 4.1 In `src/charm.py`, import `INTERNAL_ROUTE_INTEGRATION_NAME` and
  `InternalRouteIntegration`.
- [x] 4.2 Construct `self.internal_route_requirer` as a
  `TraefikRouteRequirer` bound to `INTERNAL_ROUTE_INTEGRATION_NAME`,
  mirroring the public-route requirer (including `raw=True` and the
  `model.get_relation(...)` call).
- [x] 4.3 Construct `self.internal_route_integration =
  InternalRouteIntegration(self.internal_route_requirer)`.
- [x] 4.4 Add `framework.observe` calls for `relation_joined`,
  `relation_changed`, and `relation_broken` on the new endpoint, wired to
  `_on_internal_route_changed` and `_on_internal_route_broken` respectively.
- [x] 4.5 Implement `_on_internal_route_changed` mirroring
  `_on_public_route_changed`: set `requirer._relation`, return early if not
  ready, and `submit_to_traefik(self.internal_route_integration.config)`
  only when leader. Call `self._holistic_handler(event)` at the end.
- [x] 4.6 Implement `_on_internal_route_broken` mirroring
  `_on_public_route_broken`: log when leader, set `requirer._relation`, call
  `self._holistic_handler(event)`.
- [x] 4.7 Do NOT add the internal-route integration to the Pebble layer
  inputs, to `config_files`, or to `NOOP_CONDITIONS`/`EVENT_DEFER_CONDITIONS`
  (per the "no contribution" spec requirement).

## 5. Unit tests

- [x] 5.1 Add `tests/unit/test_integrations.py` cases for
  `InternalRouteIntegration`: empty `url` when no external host; non-empty
  `url` when external host is set; `config` returns `{}` when `url` is
  empty; `config` renders a dict whose every router rule equals
  ``PathPrefix(`/admin`)``; `config` contains exactly one `web` and one
  `websecure` router; service URL points at the expected in-cluster
  hostname:port.
- [x] 5.2 Add charm-level tests (in `tests/unit/test_charm.py` or a new
  module) covering: leader unit submits the rendered config on
  `relation_changed`; non-leader unit does not call `submit_to_traefik`;
  `relation_broken` does not raise; absence of the relation does not block
  the unit from `ActiveStatus`.

## 6. Integration tests

- [x] 6.1 Add `INTERNAL_TRAEFIK_APP = "traefik-admin"` to
  `tests/integration/util.py`.
- [x] 6.2 Add an `internal_route_integration_data` fixture in
  `tests/integration/conftest.py` mirroring `public_route_integration_data`.
- [x] 6.3 In `tests/integration/test_charm.py::test_build_and_deploy`,
  deploy a second `traefik-k8s` app as `INTERNAL_TRAEFIK_APP`, integrate it
  on `:internal-route`, and include it in `all_active` / `any_error`.
- [x] 6.4 Add `test_internal_route_integration` asserting the integration
  data (`external_host`, `scheme`) is published by the internal Traefik.

## 7. Verify

- [x] 7.1 Run `tox -e fmt`.
- [x] 7.2 Run `tox -e lint`.
- [x] 7.3 Run `tox -e unit` and confirm all tests pass.
- [x] 7.4 Run `openspec validate add-internal-admin-route --strict` and
  confirm it reports the change is valid.
