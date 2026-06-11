## Context

After the `add-internal-admin-route` change, the workload can be fronted by
two Traefik integrations: the existing `public-route` (rule
``PathPrefix(`/`)``) and the new `internal-route` (rule
``PathPrefix(`/admin`)``). When both are related, the public Traefik still
serves `/admin` because `/admin` is a subset of `/`. This defeats the
security boundary the internal Traefik is meant to provide.

The fix is purely declarative — it lives in
`templates/public-route.j2`, which is rendered by
`PublicRouteIntegration.config` in `src/integrations.py` and submitted to
the related Traefik via `submit_to_traefik`. No Python control flow needs
to change.

Traefik routing rules support the boolean combinator `&&` and negation
`!` ([Traefik docs — Routers / Rule](https://doc.traefik.io/traefik/routing/routers/#rule)),
so the desired rule is expressible directly:

    PathPrefix(`/`) && !PathPrefix(`/admin`)

This matches every path that does not start with `/admin`.

## Goals / Non-Goals

**Goals:**
- Ensure requests with a `/admin` path prefix arriving at the public
  Traefik are NOT routed to the workload (return 404 at the public edge).
- Leave all other paths served by the public Traefik exactly as before.
- Apply the rule on both `web` and `websecure` entry points symmetrically.
- Make the new public-route routing contract explicit in a `public-route`
  capability spec.

**Non-Goals:**
- Authentication or authorisation on `/admin`. Access control on the admin
  surface is a property of the internal Traefik deployment.
- Adding charm config (e.g., a toggle to restore the old behaviour). The
  new rule is unconditional; operators who still need `/admin` via the
  public Traefik should not deploy this revision.
- Documenting the rest of the public-route behaviour. The new capability
  spec covers only the path-prefix contract that is relevant to this
  change; future changes can extend it.

## Decisions

### Decision 1: Use the Traefik negative path-prefix matcher

The rule on both `web` and `websecure` routers becomes:

    PathPrefix(`/`) && !PathPrefix(`/admin`)

Rationale:
- It is a single-line change to a template, exactly equivalent in effect
  to a richer alternative (e.g., enumerating the public path tree with
  positive matchers) but with zero maintenance cost.
- The ``!PathPrefix(`/admin`)`` form is documented Traefik syntax and the
  same prefix used by the internal-route template, so the two templates
  stay symmetric and easy to review.

Alternatives considered:
- **Bare ``!PathPrefix(`/admin`)``** (no positive matcher). In modern Traefik
  (v2.5+) this is syntactically accepted and produces the same routed set,
  but it was rejected for portability and reviewability:
  - Traefik versions before v2.5 require at least one positive matcher;
    a bare negation was either rejected or had undefined behaviour. The
    `traefik-k8s` charm channel and its bundled Traefik version are
    operator-controlled and not pinned here, so the combined form works
    against the widest range of deployments.
  - Traefik derives router priority from rule length/structure
    ([Routers — Priority](https://doc.traefik.io/traefik/routing/routers/#priority)).
    A bare negation produces a different (typically lower) priority than
    `positive && !negation`. Because we publish two routers per route
    (`web` and `websecure`) and the internal-route template also uses
    `PathPrefix(...)`-based matchers, keeping priorities symmetric across
    all routers avoids action-at-a-distance bugs.
  - Reviewability: the original template uses ``PathPrefix(`/`)``. ANDing
    in an exclusion reviews as a one-token addition; a wholesale matcher
    swap reviews as a behavioural change and is more error-prone.
  - Self-documenting: ``PathPrefix(`/`) && !PathPrefix(`/admin`)`` reads
    as "everything under root except admin"; a bare negation requires
    the reader to know Traefik's implicit "match-all when no positive
    matcher is present" semantics.
- **Two routers with positive matchers** (one per top-level Django URL
  prefix). Rejected: brittle, requires updating every time a new top-level
  URL is added to the app.
- **A Traefik middleware that drops `/admin`.** Rejected: more moving
  parts (a middleware definition and reference on every router) for the
  same observable behaviour.

### Decision 2: New `public-route` capability spec, scope-limited

Although there is no existing main spec for `public-route`, this change
creates one. Its scope is intentionally limited to the path-prefix
contract — what the public route SHALL and SHALL NOT match.

Rationale:
- Captures the new requirement without retroactively trying to spec all
  prior public-route behaviour.
- Leaves room for future, narrowly scoped changes to add more
  public-route requirements without entangling them with this change.

## Risks / Trade-offs

- [Risk] **Breaking change for existing deployments.** Any operator
  relying on the public Traefik for admin access will lose it on upgrade.
  → **Mitigation:** the proposal flags the change as **BREAKING**;
  release notes MUST mention it; operators must relate the
  `internal-route` endpoint to a Traefik they can reach.
- [Risk] Traefik versions that don't support `!PathPrefix(...)` in the
  rule grammar would silently misroute. → **Mitigation:** the
  `traefik-k8s` charm we integrate with uses modern Traefik (v2+), where
  the matcher boolean grammar is stable; the unit test asserts the
  rendered rule text so any future template regression is caught.
- [Trade-off] The exclusion happens at the public Traefik, not in the
  Django app. A direct in-cluster request to the workload service (e.g.,
  bypassing Traefik) still reaches `/admin`. This is acceptable because
  cluster-internal traffic is not the boundary this change is concerned
  with; it is governed by Kubernetes NetworkPolicies.
