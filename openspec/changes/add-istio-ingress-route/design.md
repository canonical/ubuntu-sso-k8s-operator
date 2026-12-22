# Design: add-istio-ingress-route

## Context

`ubuntu-sso-k8s-operator` currently supports ingress exclusively via
`charms.traefik_k8s.v2.ingress.IngressPerAppRequirer` on two endpoints:
`public-ingress` (`optional: false`) and `internal-ingress` (`optional: true`).
When deploying behind Istio Ingress Gateway (`istio-ingress-k8s`), the charm
needs fine-grained Kubernetes Gateway API `HTTPRoute` rules (exact paths, path
prefixes, and regular expressions) that the standard `ingress` interface cannot
express.

Canonical's `charmlibs-interfaces-istio-ingress-route` package
(`charmlibs.interfaces.istio_ingress_route`) provides typed Pydantic v2 models
(`IstioIngressRouteRequirer`, `IstioIngressRouteConfig`, `Listener`,
`HTTPRoute`, `HTTPPathMatch`, `BackendRef`) that `istio-ingress-k8s` translates
into Kubernetes Gateway API `Gateway` listeners and `HTTPRoute` resources.

The charm follows a strict layered architecture (`AGENTS.DESIGN.md`):

- `src/charm.py`: pure orchestration (event and action handlers only; no data
  transformations or helper methods).
- `src/integrations.py`: encapsulates all third-party relation libraries behind
  `ServiceConfigSource` and `EnvVarConvertible` protocols.
- `src/configs.py`: `ConfigFile.from_sources` merges `ServiceConfigSource`
  dictionaries using `collections.ChainMap`.

## Goals / Non-Goals

**Goals:**

- Support Istio Gateway API ingress alongside existing `ingress` endpoints by
  adding `public-route` and `internal-route` (`interface: istio_ingress_route`,
  `limit: 1`, `optional: true`) while keeping `public-ingress` and
  `internal-ingress` (`interface: ingress`, `limit: 1`, `optional: true`).
- Expose Ubuntu SSO's complete public web, OpenID, SAML, static asset, and
  legacy API path surface on `public-route` (while excluding `/admin` and
  `/preflight`) so it can share a public gateway cleanly without overlapping
  unrelated paths.
- Expose `/admin` and `/assets` on `internal-route` for Django admin site
  routing and contribute its hostname via `admin_hostnames`.
- Enforce mutual exclusion per direction (`public-ingress` vs `public-route`
  and `internal-ingress` vs `internal-route`) with clear `BlockedStatus`
  feedback.
- Strictly follow the charm's holistic `Gate -> Collect -> Deliver -> Restart`
  reconcile pattern, executing outbound `submit_config()` in the Deliver step.
- Expose `public-route` and `internal-route` in `terraform/outputs.tf`.

**Non-Goals:**

- Removing `public-ingress` or `internal-ingress` (`interface: ingress`)
  support.
- Adding charm configuration options to toggle individual route entries on or
  off.

## Decisions

### 1. Mutually Exclusive Coexistence

- **Decision**: Declare both `public-ingress` and `public-route` as
  `optional: true` in `charmcraft.yaml`. Require at least one public
  integration (otherwise report `BlockedStatus`). When both public endpoints are
  related simultaneously—or both internal endpoints are related
  simultaneously—report `BlockedStatus` and suppress conflicting reconciliation
  and route submission.
- **Rationale**: Ubuntu SSO uses a single `SSO_ROOT_URL` environment variable;
  allowing two active public ingress backends simultaneously creates ambiguity
  over which URL governs generated links, redirects, and `ALLOWED_HOSTS`.
  Mutual exclusion keeps runtime state unambiguous.
- **Alternative Considered**: Letting `public-route` silently take precedence
  over `public-ingress`. Rejected to avoid silent precedence surprises.

### 2. Facade Adapters to Avoid ChainMap Shadowing

- **Decision**: Encapsulate `IngressPerAppRequirer` in
  `PublicIngressIntegration` / `InternalIngressIntegration` and
  `IstioIngressRouteRequirer` in `PublicRouteIntegration` /
  `InternalRouteIntegration` inside `src/integrations.py`. Wrap each pair in a
  facade (`PublicEndpointIntegration` and `InternalEndpointIntegration`) that
  selects the active backend and implements `ServiceConfigSource`,
  `EnvVarConvertible` (for public), and `sync_routes()`.
- **Rationale**: `ConfigFile.from_sources` uses
  `ChainMap(*(s.to_service_configs() for s in sources))`. Passing two separate
  public sources would cause the first dict's `hostnames` key to shadow the
  second even when inactive. Facades also preserve `AGENTS.DESIGN.md` by keeping
  `src/charm.py` free of endpoint-selection branching.

### 3. Observing `relation_joined` + `ready` and Delivering Post-Gate

- **Decision**: Observe both `self.on[<route>].relation_joined` and
  `self.<route>_requirer.on.ready` in `UbuntuSSOCharm`, routing all events to
  `_holistic_handler`. Call `public_endpoint.sync_routes()` and
  `internal_endpoint.sync_routes()` inside `_holistic_handler` after
  `NOOP_CONDITIONS` and `EVENT_DEFER_CONDITIONS` pass (Deliver step).
- **Rationale**: `IstioIngressRouteRequirer` only observes `relation_changed`
  and `relation_broken` (not `relation_joined`), while `istio-ingress-k8s`
  waits for `config` in the requirer databag before emitting `ready` or writing
  `external_host` and `tls_enabled`. Observing `relation_joined` prevents a
  startup deadlock, and placing `sync_routes()` after the gate predicates
  preserves `Gate -> Collect -> Deliver -> Restart`.

### 4. Dynamic TLS Listener Port (`443` vs `80`)

- **Decision**: Build the `Listener` dynamically on every reconcile:
  `port = 443 if requirer.tls_enabled else 80`, `protocol = ProtocolType.HTTP`.
- **Rationale**: `istio-ingress-k8s` initializes a Gateway listener on port `80`
  (`HTTP`) and upgrades `istio_ingress_route` listeners via
  `to_gateway_protocol(listener.protocol, tls_enabled=...)` while keeping
  `listener.port` unchanged. Hardcoding `port=80` when `tls_enabled=True` would
  cause `istio-ingress-k8s` to create an `HTTPS` listener on port `80` alongside
  the `HTTP` listener on port `80`. Re-submitting `IstioIngressRouteConfig` when
  `requirer.on.ready` fires with `tls_enabled=True` upgrades the listener
  cleanly to port `443`.

### 5. One `HTTPRoute` per Path Match on `public-route`

- **Decision**: Emit each public path rule as its own `HTTPRoute` (with a
  single `HTTPRouteMatch` and `BackendRef(service=app_name, port=8000)` and no
  `URLRewriteFilter`) rather than bundling all paths into one `HTTPRoute`.
- **Rationale**:
  - `istio-ingress-k8s` deduplicates routes by inspecting only
    `matches[0].path.value`; one match per `HTTPRoute` ensures every path is
    checked for conflicts across applications.
  - Kubernetes Gateway API limits a single `HTTPRoute` to at most `16` rules
    (`MaxItems=16` on `HTTPRouteSpec.rules` in v1) and limits `matches` per rule
    (`MaxItems=8` in Gateway API v1.0/v1.1, `MaxItems=64` in v1.2+ with a
    `<= 128` total match budget). Emitting individual `HTTPRoute` entries avoids
    hitting both rule and match caps across all Gateway API CRD versions.
  - All routes forward directly to port `8000` (`UBUNTU_SSO_SERVER_HTTP_PORT`)
    with unstripped paths.

### 6. Admin-Scoped `internal-route` (`/admin` and `/assets`)

- **Decision**: `InternalRouteIntegration` submits two `HTTPRoute` entries—
  `PathPrefix("/admin")` and `PathPrefix("/assets")`—targeting
  `BackendRef(service=app_name, port=8000)`.
- **Rationale**: Internal ingress in `ubuntu-sso-k8s-operator` exists
  specifically for Django admin site routing (`README.md`), where `/assets` is
  needed to serve Django admin static resources. Restricting `internal-route`
  to `/admin` and `/assets` prevents public login, OpenID, and API endpoints
  from being unnecessarily exposed on the internal gateway and isolates
  `admin_hostnames` in `ALLOWED_HOSTS` with zero `SSO_ROOT_URL` contribution.

## Risks / Trade-offs

- **Brief initial restart on `SSO_ROOT_URL` update** -> Because `sync_routes()`
  runs post-gate, the first Pebble start may use the `svc.cluster.local:8000`
  fallback before `istio-ingress-k8s` replies with `external_host` and
  `tls_enabled`, triggering one Pebble restart once Istio responds. This is an
  accepted trade-off to preserve post-gate delivery.
- **Gateway hostname and TLS configuration on `istio-ingress-k8s`** ->
  `istio-ingress-k8s` ignores `HTTPRoute.hostnames` and derives `external_host`
  and `tls_enabled` from its own `external_hostname` config, LoadBalancer
  address, and `certificates` relation. Until `external_hostname` is configured,
  `SSO_ROOT_URL` may reflect the LoadBalancer IP or cluster-local fallback.
- **Authenticated vs. unauthenticated provider endpoint** -> If `forward-auth`
  is enabled on `istio-ingress-k8s`, operators must relate `public-route` to
  `istio-ingress-k8s:istio-ingress-route-unauthenticated` so login and OpenID
  endpoints are not gated behind an external auth proxy.
- **Multiple `HTTPRoute` CRDs** -> Emitting one `HTTPRoute` per path matcher
  creates ~29 small `HTTPRoute` resources in the model namespace for
  `public-route`, which remains well within Kubernetes and Istiod scaling
  limits.
