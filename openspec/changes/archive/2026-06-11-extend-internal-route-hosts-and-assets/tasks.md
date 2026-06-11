## 1. Templates

- [x] 1.1 Update `templates/internal-route.j2` so both the `web` and
      `websecure` routers use the rule
      ``PathPrefix(`/admin`) || PathPrefix(`/assets`)``; keep the
      existing service name, loadBalancer URL, and TLS block unchanged.
- [x] 1.2 Update `templates/settings.py.j2` to union public and admin
      hostnames when rendering `ALLOWED_HOSTS`, using
      `(hostnames | default([])) + (admin_hostnames | default([]))`
      and preserving the existing `ubuntu.com → launchpad.net` alias
      branch for each entry.

## 2. Integrations

- [x] 2.1 Add `InternalRouteIntegration.to_service_configs` in
      `src/integrations.py` returning `{"admin_hostnames": [...]}`
      with the internal Traefik's external hostname when
      `self.url` is non-empty, and `{"admin_hostnames": []}` when it
      is empty. Do NOT include a `hostnames` entry.
- [x] 2.2 Ensure `InternalRouteIntegration` does not contribute any
      env-vars (no `to_env_vars` method, or one that returns `{}`),
      so `SSO_ROOT_URL` stays sourced from `PublicRouteIntegration`.

## 3. Charm wiring

- [x] 3.1 In `src/charm.py`, add `self.internal_route_integration` to
      the `ServiceConfigSource` list passed to
      `ConfigFile.from_sources` inside `UbuntuSSOCharm.config_files`,
      after `self.public_route_integration` so the public-route
      `hostnames` key remains the first-match in the `ChainMap`.
- [x] 3.2 Confirm `_on_internal_route_changed` and
      `_on_internal_route_broken` already call `_holistic_handler`
      (they do today); no new handlers required.

## 4. Unit tests

- [x] 4.1 In `tests/unit/test_integrations.py`, add tests that the
      rendered `InternalRouteIntegration.config` Traefik config uses
      the rule ``PathPrefix(`/admin`) || PathPrefix(`/assets`)`` on
      both `web` and `websecure` routers, and that no other rule is
      present.
- [x] 4.2 In `tests/unit/test_integrations.py`, add tests that
      `InternalRouteIntegration.to_service_configs()` returns
      `{"admin_hostnames": [<internal_host>]}` when the requirer is
      ready, returns `{"admin_hostnames": []}` when it is not, and
      never includes a `hostnames` key.

## 5. Spec sync

- [x] 5.1 After implementation and tests pass, run
      `openspec validate "extend-internal-route-hosts-and-assets"` to
      confirm the change is still valid before archiving.

## 6. Local verification

- [x] 6.1 Run `tox -e fmt` and `tox -e lint`.
- [x] 6.2 Run `tox -e unit` and ensure all unit tests pass.
