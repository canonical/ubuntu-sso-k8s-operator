## Why

The current `internal-route` integration is functionally incomplete in two
ways that only surface once an operator actually deploys a separate
internal Traefik in front of the workload:

1. Django rejects requests that arrive over the internal Traefik because
   the internal Traefik's external hostname is never added to
   `ALLOWED_HOSTS`. Today the `InternalRouteIntegration` deliberately
   contributes nothing to the workload's service configuration (see the
   "No service-config contribution" scenario in
   `openspec/specs/internal-admin-route/spec.md`), so any request to the
   admin host returns HTTP 400 "Disallowed Host" even though the route
   itself is correct.
2. The internal Traefik only forwards `/admin`, but the Django admin
   portal HTML references static assets under `/assets/...`. Those
   requests cannot reach the workload through the internal Traefik, and
   they are excluded from the public Traefik when an operator follows the
   security boundary (sending the admin host straight to the internal
   Traefik). The admin UI therefore renders unstyled / broken.

Both issues block the intended deployment shape (admin on a private
Traefik, end-user traffic on a public Traefik) and need to be fixed
together so the admin portal is usable end-to-end.

## What Changes

- **BREAKING** Extend the `internal-route` Traefik routers to match
  ``PathPrefix(`/admin`) || PathPrefix(`/assets`)`` on both the `web` and
  `websecure` entry points, so the admin portal's static assets are
  served by the same internal Traefik that serves `/admin`.
- Have `InternalRouteIntegration` contribute the internal Traefik's
  hostname to a NEW service-config key `admin_hostnames` (distinct from
  the existing `hostnames` key contributed by `PublicRouteIntegration` /
  `IngressIntegration`), so Django accepts requests whose `Host` header
  is the internal Traefik's external host. A separate key is required
  because `ConfigFile.from_sources` aggregates sources with
  `collections.ChainMap`, which resolves duplicate keys by first-match
  and does NOT union list values — reusing `hostnames` would silently
  drop one side's contribution.
- Union both lists in `templates/settings.py.j2` when rendering
  `ALLOWED_HOSTS`, i.e. iterate `(hostnames + admin_hostnames) | select`,
  so the rendered Django settings file includes hosts from both
  integrations.
- Wire `internal_route_integration` into `UbuntuSSOCharm.config_files`
  alongside `public_route_integration` so the new `admin_hostnames`
  contribution actually reaches the rendered Django settings file.
- Re-trigger the holistic handler on `internal-route`
  `relation_joined` / `relation_changed` / `relation_broken` so the
  Django settings file is re-rendered (and the workload restarted) when
  the internal-route hostname changes.
- Keep `SSO_ROOT_URL` sourced from `public-route` only — the internal
  route remains admin-scoped and SHALL NOT influence the public root URL
  or contribute environment variables.
- Update unit tests in `tests/unit/test_integrations.py` and
  `tests/unit/test_charm.py` to cover both the new path matcher and the
  new `hostnames` contribution; add an integration assertion in
  `tests/integration/test_charm.py` if feasible.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `internal-admin-route`: the admin-only path matcher is broadened to
  include `/assets`, and the "no service-config contribution" /
  "hostnames" sub-requirement is replaced by an explicit requirement that
  the internal-route hostname is added to the workload's
  `ALLOWED_HOSTS` via a dedicated `admin_hostnames` service-config key
  (separate from the public route's `hostnames` key, to avoid the
  `ChainMap` first-match collision). The "no env-var contribution"
  sub-requirement is retained — `SSO_ROOT_URL` stays public-only.

## Impact

- **Code**
  - `templates/internal-route.j2` — extend router rules with
    ``|| PathPrefix(`/assets`)``.
  - `templates/settings.py.j2` — union `hostnames` and
    `admin_hostnames` when rendering `ALLOWED_HOSTS`.
  - `src/integrations.py` — add `InternalRouteIntegration.to_service_configs`
    returning `{"admin_hostnames": [...]}` (NOT `hostnames`, to avoid
    `ChainMap` collision with `PublicRouteIntegration`).
  - `src/charm.py` — include `self.internal_route_integration` in
    `config_files`; ensure `_on_internal_route_changed` /
    `_on_internal_route_broken` already invoke `_holistic_handler`
    (they do today) and that the holistic handler picks up the new
    contribution.
- **Specs**
  - `openspec/specs/internal-admin-route/spec.md` updated via delta to
    cover both behavioural changes.
- **Tests**
  - `tests/unit/test_integrations.py` — assert the rendered Traefik
    config includes the `/assets` matcher and that
    `to_service_configs` returns `{"admin_hostnames": [...]}` with the
    expected hostnames.
  - `tests/unit/test_charm.py` — assert the Django settings file
    contains the internal-route hostname in `ALLOWED_HOSTS` (alongside
    the public-route hostname) when both relations are ready.
- **Operator-visible**
  - Existing `internal-route` deployments will see their Traefik dynamic
    config change to route an additional path prefix; this is the
    intended behaviour and is called out as **BREAKING** because any
    operator currently relying on `/assets` being served by the public
    Traefik must now ensure their internal Traefik can serve it.
  - Operators who do not deploy the internal Traefik are unaffected
    (the integration remains optional).
- **No** changes to `charmcraft.yaml`, dependencies, database schema, or
  the public-route template.
