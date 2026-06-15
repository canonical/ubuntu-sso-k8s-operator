## Why

Administrative endpoints (Django admin under `/admin`) are currently exposed
through the same public `traefik-route` integration as end-user traffic. There
is no way for operators to route admin traffic through a separate, internally
scoped Traefik instance with different security boundaries (private network,
restricted ACLs, separate certificates). Adding a dedicated `internal-route`
integration lets operators front `/admin` with an internal Traefik while
leaving the public route untouched for ordinary users.

## What Changes

- Add a new optional `internal-route` requires endpoint to `charmcraft.yaml`
  using the `traefik_route` interface (limit 1).
- Add an `InternalRouteIntegration` class that submits a Traefik configuration
  matching only `PathPrefix('/admin')` (both `web` and `websecure` entry
  points) for the workload service.
- Add a `templates/internal-route.j2` Jinja template producing that
  `/admin`-only routing config.
- Wire the new integration in `src/charm.py` with `relation_joined`,
  `relation_changed`, and `relation_broken` observers that submit / clear the
  Traefik config, mirroring the existing public-route handling.
- The integration is **optional**: charm status does not depend on it, and it
  contributes no service configs or env vars (the public route remains the
  source of truth for `SSO_ROOT_URL`).

## Capabilities

### New Capabilities
- `internal-admin-route`: Expose the workload's `/admin` paths through a
  dedicated, optional `traefik-route` integration so admin traffic can be
  served by a separate (internal) Traefik instance.

### Modified Capabilities
<!-- None. The public-route behaviour is unchanged in this change. -->

## Impact

- `charmcraft.yaml`: new `requires.internal-route` entry.
- `src/constants.py`: new `INTERNAL_ROUTE_INTEGRATION_NAME` constant.
- `src/integrations.py`: new `InternalRouteIntegration` class.
- `src/charm.py`: new requirer, integration instance, and three event
  observers.
- `templates/internal-route.j2`: new Jinja template for the `/admin`-only
  Traefik config.
- `tests/unit/`: new unit tests for `InternalRouteIntegration` and the new
  charm event handlers.
- `tests/integration/`: deploy a second `traefik-k8s` app (`traefik-admin`),
  integrate it on `internal-route`, and cover the optional-removal scenario.
- No breaking changes; no impact on existing relations, env vars, service
  configs, Pebble layer, or stored state.
