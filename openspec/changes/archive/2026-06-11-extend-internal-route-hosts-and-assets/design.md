## Context

The `internal-route` integration introduced in
`add-internal-admin-route` and tightened in
`exclude-admin-from-public-route` lets operators front the workload's
`/admin` paths with a private Traefik separate from the public one. Two
gaps surfaced in real deployments:

1. **Hostname rejection.** The workload's Django settings template
   (`templates/settings.py.j2`) builds `ALLOWED_HOSTS` from a single
   `hostnames` service-config key. Today only `PublicRouteIntegration`
   contributes to it (via
   `UbuntuSSOCharm.config_files` in `src/charm.py`). When a request
   arrives at the workload with the internal Traefik's external host in
   the `Host` header, Django responds `400 Bad Request (Disallowed
   Host)` even though Traefik routed correctly.
2. **Broken admin UI.** The internal Traefik routes only `/admin*`
   (`templates/internal-route.j2`). Django admin pages reference static
   resources under `/assets/...`; with the public route excluding
   `/admin` and the internal route excluding `/assets`, neither side
   serves them, and the admin UI renders unstyled.

The aggregation of service-config sources is done by
`ConfigFile.from_sources` in `src/configs.py`:

```python
configs: MutableMapping[str, Any] = ChainMap(
    *(source.to_service_configs() for source in service_config_sources)
)
rendered = template.render(configs)
```

`collections.ChainMap` resolves duplicate keys by **first-match**; it
does not merge list values. So if two sources both contributed
`{"hostnames": [...]}`, one side's list would be silently dropped.

## Goals / Non-Goals

**Goals:**
- Allow requests routed via the internal Traefik to be accepted by
  Django (extend `ALLOWED_HOSTS`) without dropping the public route's
  hosts.
- Serve the admin portal's static assets through the same internal
  Traefik that serves `/admin`, preserving the security boundary
  established by `exclude-admin-from-public-route`.
- Keep each integration class (`PublicRouteIntegration`,
  `InternalRouteIntegration`, `IngressIntegration`) self-contained:
  each owns its own contribution; the charm only wires them in.
- Make the rendered settings file deterministic, idempotent across
  events, and re-rendered when the internal-route hostname changes.

**Non-Goals:**
- Changing `SSO_ROOT_URL` or any other workload env-var based on the
  internal route. `SSO_ROOT_URL` stays sourced from `public-route`.
- Generalising `ChainMap` aggregation to merge arbitrary list-valued
  keys. The scope of the merge is exactly the `ALLOWED_HOSTS` list.
- Cleaning up the dormant `hostnames` collision between
  `IngressIntegration` and `PublicRouteIntegration` (only
  `PublicRouteIntegration` is wired into `config_files` today). That is
  pre-existing and out of scope for this fix.
- Adding new charm config to toggle the `/assets` matcher; the route is
  unconditionally broadened.
- Changes to the public-route template, `charmcraft.yaml`, dependencies,
  database, or migrations.

## Decisions

### Decision 1: New `admin_hostnames` service-config key (Option 1)

`InternalRouteIntegration.to_service_configs()` returns
`{"admin_hostnames": [<internal_host>]}` — a **new key**, distinct from
the existing `hostnames`. `templates/settings.py.j2` unions the two
lists when iterating `ALLOWED_HOSTS`:

```jinja
ALLOWED_HOSTS = [
{%- for hostname in (hostnames + admin_hostnames) | select %}
    "{{ hostname }}",
  {%- if 'ubuntu.com' in hostname %}
    "{{ hostname | replace('ubuntu.com', 'launchpad.net') }}",
  {%- endif %}
{%- endfor %}
]
```

The template uses `default([])` (or equivalent guard) so missing keys
do not raise `UndefinedError`.

Rationale:
- `ConfigFile.from_sources` aggregates via `ChainMap`, which would drop
  one side if both used the same `hostnames` key. A separate key makes
  the union explicit and local to one Jinja line.
- Each integration class stays a self-contained `ServiceConfigSource`:
  it knows its own hostnames and contributes them under its own key.
  No new aggregator or charm-side merge logic.
- The blast radius is one new key, one Jinja change. `ChainMap`
  semantics for every other key are unaffected.

Alternatives considered:
- **Option 2 — aggregator in the charm.** A `HostnameAggregator`
  helper would collect hostnames from both integrations and contribute
  a single merged `hostnames` list. Rejected: adds a new abstraction
  whose only job is to undo the `ChainMap` semantics for one key, and
  spreads ownership (each integration would still know its own host,
  but the merge would live elsewhere).
- **Option 3 — make `from_sources` merge list-valued keys.** Replace
  `ChainMap` with a custom merger that unions lists on collision.
  Rejected: changes behaviour for every existing and future
  service-config key; risks silent semantic drift for unrelated
  contributors.
- **Reusing `hostnames`.** Rejected as it reproduces the bug we are
  fixing.

### Decision 2: Extend the matcher with ``|| PathPrefix(`/assets`)``

The internal-route routers (both `web` and `websecure`) get the rule:

    PathPrefix(`/admin`) || PathPrefix(`/assets`)

Rationale:
- The matcher is the smallest change that satisfies the requirement
  ("serve admin AND admin's static assets via the internal Traefik")
  and mirrors the boolean style already used in
  `templates/public-route.j2` (``PathPrefix(`/`) && !PathPrefix(`/admin`)``).
- Symmetric across both entry points, matching the pattern in the
  existing internal-route template.
- Traefik documents both `&&` and `||` combinators
  ([Routers / Rule](https://doc.traefik.io/traefik/routing/routers/#rule));
  the same Traefik version that supports `!PathPrefix(...)` supports
  `||`.

Alternatives considered:
- **Two separate router pairs**, one for `/admin` and one for `/assets`.
  Rejected: doubles the router count, makes priority handling more
  brittle, and complicates the template for no behavioural gain.
- **A single broader matcher** (e.g., ``PathPrefix(`/`)``). Rejected:
  defeats the security boundary that `exclude-admin-from-public-route`
  established.
- **Hard-coding `/assets` in a middleware.** Rejected: middlewares
  don't gate routing; they post-process matched requests.

### Decision 3: Mirror the public-route relation lifecycle for re-render

The handlers `_on_internal_route_changed` and
`_on_internal_route_broken` in `src/charm.py` already call
`_holistic_handler`, which re-runs `PebbleService.plan(...,
*self.config_files)`. With `internal_route_integration` added to
`config_files`, the Django settings file is automatically re-rendered
(and the workload restarted via `ContainerFile`-diff logic in
`PebbleService.plan`) whenever the internal-route relation appears,
changes, or disappears. No new event handlers are required.

Rationale:
- Reuses the existing holistic pipeline that already covers the public
  route; keeps both routes symmetric for future reviewers.
- Avoids a parallel, ad-hoc settings-file write path.

## Risks / Trade-offs

- [Risk] **Spec drift.** The
  `internal-admin-route` spec currently contains "No service-config
  contribution" and "No env-var contribution" sub-requirements. We MUST
  rewrite the "no service-config" sub-requirement to instead require the
  `admin_hostnames` contribution; the "no env-var contribution" stays.
  → **Mitigation:** the modified spec delta is part of this change;
  archive tooling will fail if the delta is missing.
- [Risk] **Stale `admin_hostnames` after relation broken.** If
  `InternalRouteIntegration.url` falls back to empty when the requirer
  is not ready, `to_service_configs` returns
  `{"admin_hostnames": []}`. The Jinja union `(hostnames +
  admin_hostnames)` collapses to just `hostnames`, so Django re-tightens
  on broken. → **Mitigation:** assert this in unit tests; the same
  shape mirrors how `PublicRouteIntegration.to_service_configs` handles
  an empty URL.
- [Risk] **`UndefinedError` if `admin_hostnames` is absent.** Old
  callers of `ConfigFile.from_sources` (e.g., tests) that don't pass
  `InternalRouteIntegration` would render with no `admin_hostnames`
  key. → **Mitigation:** in `settings.py.j2`, use
  `(hostnames | default([])) + (admin_hostnames | default([]))` so the
  template is robust to either key being absent; unit tests already
  cover the public-only path.
- [Risk] **Operator broadcasts `/assets` via the public route too.**
  Some operators may have layered their own Traefik in front, expecting
  `/assets` to land on the public side. They will still get `/assets`
  there too (the public route already serves "everything except
  `/admin`"); the change is additive on the internal side, so no public
  behaviour is lost. → **Mitigation:** none required.
- [Trade-off] **Two sources of truth for hostnames** in the template
  (`hostnames` and `admin_hostnames`). The template's union line is the
  single integration point. Acceptable cost for keeping each
  integration class self-contained.
- [Trade-off] **`/assets` is broadened unconditionally.** Operators who
  want `/assets` to remain on the public Traefik only would need to
  redesign upstream routing. We document this as the intended
  behaviour in the modified spec; not flagged as a separate
  breaking-config knob.

## Migration Plan

1. Land code + template + spec changes in one revision.
2. On upgrade, the charm re-renders the Django settings file with the
   union'd `ALLOWED_HOSTS`. If the file content differs, `PebbleService.plan`
   restarts the workload (existing diff logic in `src/services.py`).
3. The internal Traefik picks up the new dynamic config the next time
   `_on_internal_route_changed` fires (relation_changed on upgrade-charm
   normally triggers it; otherwise an operator can `juju run --unit
   ubuntu-sso/leader -- ./hooks/upgrade-charm` analogue, or simply wait
   for the next relation event).
4. **Rollback:** revert the revision. The previous template (admin-only
   matcher) and previous integration (no `admin_hostnames`
   contribution) are restored; Django re-renders without the internal
   hostname.

## Open Questions

- None blocking. The set of static-asset prefixes is documented as
  `/assets` only; if Django/SSO ever moves admin assets under a
  different prefix, a follow-up change updates the matcher.
