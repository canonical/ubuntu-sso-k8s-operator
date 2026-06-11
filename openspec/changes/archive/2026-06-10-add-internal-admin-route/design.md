## Context

The charm currently exposes the workload through a single `traefik-route`
integration (`public-route`) whose Jinja template (`templates/public-route.j2`)
matches `PathPrefix('/')` on both `web` and `websecure` entry points and
forwards traffic to `http://<app>.<model>.svc.cluster.local:8000`. That
template is rendered by `PublicRouteIntegration.config` in
`src/integrations.py` and submitted to Traefik in
`UbuntuSSOCharm._on_public_route_changed`.

Operators have asked for the ability to front the Django admin (`/admin`)
through a *separate*, internally scoped Traefik instance — typically reachable
only from inside a private network — while keeping public end-user traffic on
the existing public Traefik. The two Traefiks have different TLS, ACLs, and
network reachability, so the routing decision must happen at the Traefik
layer, not inside the Django app.

The existing `traefik_route` lib (`charms.traefik_k8s.v0.traefik_route`)
supports multiple, independent `TraefikRouteRequirer` instances on the same
charm, each bound to a different relation name. This is the same pattern
already used by other Canonical charms that publish more than one Traefik
config.

## Goals / Non-Goals

**Goals:**
- Provide a new optional `internal-route` integration that submits a Traefik
  configuration matching only `PathPrefix('/admin')`.
- Keep the public-route integration and its behaviour unchanged.
- Keep charm status independent of the internal route — being unrelated MUST
  NOT block the charm from reaching `ActiveStatus`.
- Mirror the public-route event-handling pattern (`relation_joined`,
  `relation_changed`, `relation_broken`) for predictability.

**Non-Goals:**
- Restricting the public route so that `/admin` is *only* served by the
  internal route. Today the public route still answers `/admin` because its
  rule is `PathPrefix('/')`. Changing that is out of scope for this change
  and would be a breaking modification of the `public-route` capability — to
  be revisited in a follow-up.
- Authentication, authorisation, or IP allow-listing on the admin path. Those
  are properties of the *internal* Traefik deployment, not of this charm.
- Contributing a new `SSO_ROOT_URL` or any service config from the internal
  route. The public URL remains the user-facing canonical URL.

## Decisions

### Decision 1: New `InternalRouteIntegration` class, not a parameterised one

We add a dedicated `InternalRouteIntegration` class alongside
`PublicRouteIntegration` in `src/integrations.py` rather than generalising
`PublicRouteIntegration` to take a template path / rule.

Rationale:
- The two integrations differ in more than just the rule: the internal route
  intentionally does *not* contribute `to_service_configs` or `to_env_vars`,
  whereas the public route does (it sets `hostnames` and `SSO_ROOT_URL`).
  Forcing both into one parameterised class would require flags and obscure
  the contract.
- A second concrete class keeps each integration easy to read and test in
  isolation, matching the rest of `integrations.py`.

Alternative considered: subclass `PublicRouteIntegration` and override
`config`/`to_env_vars`. Rejected because `PublicRouteIntegration` is not
currently designed for extension and inheritance would couple the two
behaviours.

### Decision 2: Separate Jinja template `templates/internal-route.j2`

We add a sibling template rather than parameterising `public-route.j2` with a
`rule` variable.

Rationale:
- Templates here are tiny and easy to read; a literal template makes the
  generated Traefik JSON obvious during review.
- The router/service identifiers in the template differ between the two
  routes (we use an `admin-router` suffix in the internal template) and
  Traefik requires unique names per Traefik instance — explicit templates
  prevent accidental collisions.

### Decision 3: Optional integration, no charm-status contribution

The new endpoint is declared `optional: true` in `charmcraft.yaml`. The
`_on_collect_status` flow and the `NOOP_CONDITIONS` tuple in `src/utils.py`
are NOT extended for it.

Rationale:
- Existing deployments must continue to work after upgrade with no new
  required relation.
- The internal route is a deployment-topology choice, not a functional
  prerequisite for the SSO service.

### Decision 4: Event-handling mirrors public-route exactly

Three observers: `_on_internal_route_changed` (joined + changed) and
`_on_internal_route_broken`. They reuse the same `_relation` work-around used
for the public route (`self.internal_route_requirer._relation =
event.relation`) because both requirers are instances of the same
`TraefikRouteRequirer` and exhibit the same library behaviour.

The changed handler submits config only when the unit is leader and the
requirer reports `is_ready()`. The broken handler logs and clears, mirroring
the public handler.

Rationale: predictability and reviewability — anyone who knows the public
flow knows the internal flow.

## Risks / Trade-offs

- [Risk] The public route still answers `/admin` because its rule is
  `PathPrefix('/')`, so adding the internal route does not by itself prevent
  admin traffic from reaching the public Traefik. → **Mitigation:** documented
  as a Non-Goal; operators who need strict isolation must additionally
  configure the public Traefik to drop `/admin`, or a follow-up change can
  narrow the public-route rule (which would be a breaking modification of the
  `public-route` capability).
- [Risk] Two `TraefikRouteRequirer` instances on the same charm share the
  same lib version; a future lib upgrade could change relation handling and
  affect both routes. → **Mitigation:** lib is already pinned via the charm
  libs; the parallel implementation means both routes are exercised by unit
  tests, surfacing regressions early.
- [Trade-off] The internal route deliberately contributes no env vars or
  service configs, so the workload has no way to know it is being fronted
  internally. This is acceptable because Django does not need to distinguish
  the source Traefik for `/admin`; routing/security is a Traefik concern.
