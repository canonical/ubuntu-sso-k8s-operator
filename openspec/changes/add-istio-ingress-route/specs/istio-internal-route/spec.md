# istio-internal-route Specification

## Purpose

Define the internal `istio_ingress_route` integration contract for the Ubuntu
SSO charm (`internal-route`), covering endpoint declaration, mutually exclusive
coexistence with `internal-ingress`, admin-scoped `HTTPRoute` rules, and
`admin_hostnames` isolation.

## ADDED Requirements

### Requirement: Internal-route endpoint declaration and coexistence

The charm SHALL declare an optional `internal-route` requires endpoint in
`charmcraft.yaml` using the `istio_ingress_route` interface with `limit: 1`
(`optional: true`), coexisting alongside `internal-ingress`
(`interface: ingress`, `limit: 1`, `optional: true`). Absence of both internal
endpoints SHALL NOT block the charm. Integrating both `internal-ingress` and
`internal-route` simultaneously SHALL be mutually exclusive. The companion
Terraform module (`terraform/outputs.tf`) SHALL expose
`internal-route = "internal-route"` in `output "requires"`.

#### Scenario: Metadata declares optional internal-ingress and internal-route

- **WHEN** an operator inspects `charmcraft.yaml`
- **THEN** `requires.internal-ingress` SHALL have `interface: ingress`,
  `limit: 1`, and `optional: true`
- **AND** `requires.internal-route` SHALL have `interface: istio_ingress_route`,
  `limit: 1`, and `optional: true`

#### Scenario: Absence of both internal endpoints does not block activation

- **WHEN** neither `internal-ingress` nor `internal-route` is related and all
  required relations and configs are satisfied
- **THEN** the unit SHALL reach `ActiveStatus` without any missing internal
  integration warning or block

#### Scenario: Both internal-ingress and internal-route are integrated simultaneously

- **WHEN** both `internal-ingress` and `internal-route` relations exist on the
  charm
- **THEN** the unit SHALL report `BlockedStatus` indicating that
  `internal-ingress` and `internal-route` are mutually exclusive
- **AND** `_holistic_handler` SHALL NOT submit `internal-route` configuration
  while the conflict exists

#### Scenario: Terraform outputs expose internal-route

- **WHEN** `terraform/outputs.tf` is inspected
- **THEN** `output "requires"` SHALL include `internal-route = "internal-route"`
  alongside `internal-ingress`

### Requirement: Internal-route admin-only Istio HTTPRoute contract

The leader unit SHALL, when `internal-route` is integrated (and
`internal-ingress` is absent), execute route submission in the Deliver step of
`_holistic_handler` (after `NOOP_CONDITIONS` and `EVENT_DEFER_CONDITIONS` pass)
upon `internal-route` `relation_joined` and `IstioIngressRouteRequirer.on.ready`
events. The submitted `IstioIngressRouteConfig` SHALL expose two `HTTPRoute`
entries—`PathPrefix("/admin")` and `PathPrefix("/assets")`—targeting
`BackendRef(service=self.app.name, port=8000)` on
`Listener(port=443 if tls_enabled else 80, protocol=ProtocolType.HTTP)`. It
SHALL NOT expose `/` or any other public endpoint.

#### Scenario: Leader submits /admin and /assets routes on internal gateway

- **WHEN** `internal-route` is related on the leader unit with all gates
  satisfied
- **THEN** `IstioIngressRouteRequirer.submit_config` SHALL be called with
  `model = self.model.name`,
  `Listener(port=443 if tls_enabled else 80, protocol=ProtocolType.HTTP)`, and
  two `HTTPRoute` entries matching `PathPrefix("/admin")` and
  `PathPrefix("/assets")` targeting `BackendRef(service=self.app.name, port=8000)`
- **AND** no `HTTPRoute` SHALL match `/`

#### Scenario: Non-leader unit does not submit internal-route config

- **WHEN** an `internal-route` event or holistic reconcile runs on a non-leader
  unit
- **THEN** the unit SHALL NOT call `submit_config` on the internal-route
  requirer and SHALL NOT raise `UnauthorizedError`

### Requirement: Internal-route hostname isolation and ALLOWED_HOSTS integration

The `internal-route` integration SHALL NOT alter `public-route` or
`public-ingress` submissions and SHALL NOT contribute `SSO_ROOT_URL` or any
environment variable to the workload Pebble layer. When `internal-route` is
active and reports a non-empty `external_host`, the internal endpoint facade
SHALL contribute `{"admin_hostnames": [external_host]}` to
`ConfigFile.from_sources`, ensuring Django `ALLOWED_HOSTS` accepts requests
arriving via the internal gateway without colliding with `hostnames`.

#### Scenario: Internal-route contributes admin_hostnames to ALLOWED_HOSTS

- **WHEN** `internal-route` is active (without `internal-ingress`) and
  `external_host = "admin.sso.internal"`
- **THEN** `to_service_configs()` SHALL return
  `{"admin_hostnames": ["admin.sso.internal"]}`
- **AND** the rendered Django settings file SHALL include `"admin.sso.internal"`
  in `ALLOWED_HOSTS`

#### Scenario: Internal-route relation broken removes admin hostname

- **WHEN** `internal-route` is broken and `external_host` becomes empty
- **THEN** `to_service_configs()` SHALL return `{"admin_hostnames": []}`
- **AND** subsequent reconciliation SHALL remove the previous internal hostname
  from `ALLOWED_HOSTS`

#### Scenario: Internal-route never modifies SSO_ROOT_URL

- **WHEN** `internal-route` reports `external_host = "admin.sso.internal"`
  alongside an active public endpoint
- **THEN** `SSO_ROOT_URL` in the Pebble layer SHALL remain derived exclusively
  from the active public endpoint
