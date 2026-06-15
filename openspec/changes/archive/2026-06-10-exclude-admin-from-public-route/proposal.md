## Why

The `add-internal-admin-route` change introduced a dedicated `internal-route`
integration for `/admin`, but the existing public Traefik still answers
`/admin` because its routing rule is ``PathPrefix(`/`)``. Operators who relate
both routes expect admin traffic to flow exclusively through the internal
Traefik (with its private network and stricter ACLs). Today the public path
remains reachable, defeating the security boundary.

## What Changes

- **BREAKING**: change the public-route Traefik rule from
  ``PathPrefix(`/`)`` to ``PathPrefix(`/`) && !PathPrefix(`/admin`)`` for both
  the `web` and `websecure` entry points. After this change, requests to
  `/admin*` reaching the public Traefik will return 404; only the internal
  Traefik will serve them.
- Update `templates/public-route.j2` accordingly (no Python code changes).
- Document the breaking behaviour in the spec and design.

## Capabilities

### New Capabilities
- `public-route`: Capture the public Traefik routing contract for the
  workload — specifically, which path prefixes the public route SHALL and
  SHALL NOT match.

### Modified Capabilities
<!-- None. There is no existing main spec for the public-route capability;
     the new spec only documents the contract relevant to this change. -->

## Impact

- `templates/public-route.j2`: rule on both routers updated to exclude
  `/admin`.
- `tests/unit/test_integrations.py`: extend
  `TestPublicRouteIntegration::test_config_with_url` (or add a sibling
  case) to assert the new rule.
- `openspec/specs/public-route/spec.md`: new main spec created at sync
  time.
- **Operator-visible breakage:** any deployment that previously exposed
  `/admin` through the public Traefik will lose that access once this
  charm revision is applied. Operators MUST either (a) accept that the
  admin UI is gone from the public host, or (b) also relate the
  `internal-route` endpoint to a Traefik that they reach through the
  desired network.
- No charm-status, env-var, service-config, or stored-state changes.
- No integration-test additions strictly required — the
  `add-internal-admin-route` change already integrates the internal route
  end-to-end. A targeted assertion on the published public-route
  configuration could be added if desired.
