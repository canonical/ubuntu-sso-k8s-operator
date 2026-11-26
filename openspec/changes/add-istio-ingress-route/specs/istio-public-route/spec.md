# istio-public-route Specification

## Purpose

Define the public `istio_ingress_route` integration contract for the Ubuntu SSO
charm (`public-route`), covering endpoint declaration, mutually exclusive
coexistence with `public-ingress`, `HTTPRoute` path rules, TLS-aware listener
selection, and `SSO_ROOT_URL` / `ALLOWED_HOSTS` derivation.

## ADDED Requirements

### Requirement: Public-route endpoint declaration and coexistence

The charm SHALL declare an optional `public-route` requires endpoint in
`charmcraft.yaml` using the `istio_ingress_route` interface with `limit: 1`
(`optional: true`), and SHALL change `public-ingress` (`interface: ingress`,
`limit: 1`) to `optional: true`. At least one of `public-ingress` or
`public-route` MUST be integrated, and the two integrations SHALL be mutually
exclusive. The companion Terraform module (`terraform/outputs.tf`) SHALL expose
`public-route = "public-route"` in `output "requires"`.

#### Scenario: Metadata declares optional public-ingress and public-route

- **WHEN** an operator inspects `charmcraft.yaml`
- **THEN** `requires.public-ingress` SHALL have `interface: ingress`,
  `limit: 1`, and `optional: true`
- **AND** `requires.public-route` SHALL have `interface: istio_ingress_route`,
  `limit: 1`, and `optional: true`

#### Scenario: Neither public-ingress nor public-route is integrated

- **WHEN** status is collected with neither `public-ingress` nor `public-route`
  related
- **THEN** the unit SHALL report `BlockedStatus` indicating a missing public
  ingress integration

#### Scenario: Both public-ingress and public-route are integrated simultaneously

- **WHEN** both `public-ingress` and `public-route` relations exist on the charm
- **THEN** the unit SHALL report `BlockedStatus` indicating that
  `public-ingress` and `public-route` are mutually exclusive
- **AND** `_holistic_handler` SHALL NOT reconcile workload configuration or
  submit `public-route` data while the conflict exists

#### Scenario: Terraform outputs expose public-route

- **WHEN** `terraform/outputs.tf` is inspected
- **THEN** `output "requires"` SHALL include `public-route = "public-route"`
  alongside `public-ingress`

### Requirement: Public-route Istio HTTPRoute contract

The leader unit SHALL, when `public-route` is integrated (and `public-ingress`
is absent), submit an `IstioIngressRouteConfig` to `istio-ingress-route`
targeting backend service `self.app.name` on `UBUNTU_SSO_SERVER_HTTP_PORT`
(`8000`) with no URL rewrite filters. Each path rule SHALL be submitted as its
own `HTTPRoute` entry with a single `HTTPPathMatch`. The submitted routes SHALL
include:

- Root path: `Exact("/")`
- Standard and legacy prefixes: `PathPrefix("/api/v2")`,
  `PathPrefix("/api/1.0")`, `PathPrefix("/api/1.1")`, `PathPrefix("/assets")`,
  `PathPrefix("/combo")`, `PathPrefix("/saml")`, `PathPrefix("/token")`,
  `PathPrefix("/confirm-account")`, `PathPrefix("/openid")`,
  `PathPrefix("/consumer")`, `PathPrefix("/verify")`, `PathPrefix("/delete")`,
  `PathPrefix("/invalidate-email")`, `PathPrefix("/terms")`, and
  `PathPrefix("/privacy")`
- Exact endpoints: `Exact("/two_factor_auth")`, `Exact("/set_language")`,
  `Exact("/logout/")`, `Exact("/login_by_token")`, `Exact("/sync_2fa")`,
  `Exact("/activity")`, `Exact("/ssh-keys")`, `Exact("/robots.txt")`, and
  `Exact("/one-redirect")`
- Regular-expression endpoints:
  `RegularExpression("^/\\+.*$")`,
  `RegularExpression("^/[A-Za-z0-9]{16}(/.*)?$")`,
  `RegularExpression("^/device-(list|addition|removal/.*|rename/.*|print/.*|generate/.*|verify)$")`,
  and `RegularExpression("^/[A-Za-z_]+/\\+openid$")`

The submitted configuration SHALL NOT include `/admin` or `/preflight`.

#### Scenario: Leader submits all public Ubuntu SSO HTTPRoutes

- **WHEN** the leader unit runs the holistic handler with `public-route`
  related and prerequisites satisfied
- **THEN** `IstioIngressRouteRequirer.submit_config` SHALL be called with
  `model = self.model.name`
- **AND** every `HTTPRoute` SHALL reference
  `BackendRef(service=self.app.name, port=8000)` with `filters` unset or empty
- **AND** every `HTTPRoute` SHALL contain exactly one `HTTPRouteMatch` covering
  its assigned path rule
- **AND** all required root, prefix, exact, and regular-expression paths SHALL
  be present

#### Scenario: Non-leader unit does not submit public-route config

- **WHEN** the holistic handler or `public-route` event runs on a non-leader
  unit
- **THEN** the unit SHALL NOT call `submit_config` and SHALL NOT raise
  `UnauthorizedError`

#### Scenario: Admin and preflight paths are excluded from public-route

- **WHEN** the submitted `IstioIngressRouteConfig` for `public-route` is
  inspected
- **THEN** no `HTTPRoute` matcher SHALL target `/admin` or `/preflight`

### Requirement: TLS-aware listener selection and post-gate delivery lifecycle

The charm SHALL observe both `public-route` `relation_joined` and
`IstioIngressRouteRequirer.on.ready` events, routing them to
`_holistic_handler`. Outbound route submission SHALL execute in the Deliver step
of `_holistic_handler` only after `NOOP_CONDITIONS` and
`EVENT_DEFER_CONDITIONS` pass. The `Listener` submitted in
`IstioIngressRouteConfig` SHALL use `ProtocolType.HTTP` with port `443` when
`requirer.tls_enabled` is `True` and port `80` when `requirer.tls_enabled` is
`False`.

#### Scenario: Initial join submits port 80 HTTP listener after gates pass

- **WHEN** `public-route` `relation_joined` fires on the leader unit with all
  `NOOP_CONDITIONS` and `EVENT_DEFER_CONDITIONS` satisfied and `tls_enabled` is
  `False`
- **THEN** `_holistic_handler` SHALL submit `IstioIngressRouteConfig` with a
  single `Listener(port=80, protocol=ProtocolType.HTTP)` bound to all
  `http_routes`

#### Scenario: TLS upgrade re-submits port 443 listener

- **WHEN** `IstioIngressRouteRequirer.on.ready` fires with `tls_enabled` equal
  to `True` and all gates satisfied
- **THEN** `_holistic_handler` SHALL re-submit `IstioIngressRouteConfig` with
  `Listener(port=443, protocol=ProtocolType.HTTP)` bound to all `http_routes`

#### Scenario: Unmet gates prevent premature route submission

- **WHEN** `public-route` `relation_joined` fires while a `NOOP_CONDITIONS` or
  `EVENT_DEFER_CONDITIONS` prerequisite is unmet
- **THEN** `_holistic_handler` SHALL return early (or defer on container
  connectivity) without calling `submit_config`

### Requirement: Public-route SSO_ROOT_URL and ALLOWED_HOSTS derivation

The public endpoint adapter SHALL, when `public-route` is active (and
`public-ingress` is absent), derive `SSO_ROOT_URL` (`EnvVarConvertible`) and
`hostnames` (`ServiceConfigSource`) from
`IstioIngressRouteRequirer.external_host` and
`IstioIngressRouteRequirer.tls_enabled`, falling back to the internal cluster
service URL when `external_host` is empty.

#### Scenario: External host and TLS enabled produce HTTPS URL and hostname

- **WHEN** `public-route` reports `external_host = "sso.example.com"` and
  `tls_enabled = True`
- **THEN** `to_env_vars()` SHALL return
  `{"SSO_ROOT_URL": "https://sso.example.com"}`
- **AND** `to_service_configs()` SHALL return
  `{"hostnames": [f"{app}.{model}.svc.cluster.local", "sso.example.com"]}`

#### Scenario: External host without TLS produces HTTP SSO_ROOT_URL

- **WHEN** `public-route` reports `external_host = "sso.example.com"` and
  `tls_enabled = False`
- **THEN** `to_env_vars()` SHALL return
  `{"SSO_ROOT_URL": "http://sso.example.com"}`

#### Scenario: Empty external host falls back to cluster-local URL

- **WHEN** `public-route` is related but `external_host` is empty (`""`) or
  the relation is broken
- **THEN** `to_env_vars()` SHALL return
  `{"SSO_ROOT_URL": f"http://{app}.{model}.svc.cluster.local:8000"}`
- **AND** `to_service_configs()` SHALL return
  `{"hostnames": [f"{app}.{model}.svc.cluster.local"]}`
