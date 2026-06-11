# internal-admin-route Specification

## ADDED Requirements

### Requirement: Internal-route relation endpoint

The charm SHALL declare an optional `internal-route` requires endpoint using
the `traefik_route` interface with `limit: 1`, so an operator can relate the
charm to a dedicated internal Traefik instance independently of the existing
`public-route` endpoint.

#### Scenario: Endpoint is declared and optional
- **WHEN** the operator inspects `charmcraft.yaml`
- **THEN** the `requires.internal-route` entry SHALL exist with
  `interface: traefik_route`, `limit: 1`, and `optional: true`

#### Scenario: Absence does not block charm activation
- **WHEN** the charm is deployed with the `database`, `ingress`,
  `public-route`, and `cache` relations satisfied but with no
  `internal-route` relation present
- **THEN** the unit SHALL still be able to reach `ActiveStatus`
- **AND** the absence of `internal-route` SHALL NOT produce a blocked or
  waiting status message that mentions the internal route

### Requirement: Admin-only Traefik configuration

When the `internal-route` relation is ready, the charm SHALL submit a
Traefik configuration to the related Traefik unit that routes ONLY requests
whose path starts with `/admin` to the workload's HTTP port
(`UBUNTU_SSO_SERVER_HTTP_PORT`), on both the `web` and `websecure` entry
points.

#### Scenario: Submitted config matches only /admin
- **WHEN** the leader unit submits the internal-route config to Traefik
- **THEN** every router in the submitted Traefik config SHALL use the rule
  ``PathPrefix(`/admin`)``
- **AND** no router SHALL use a rule that matches `/` or any non-`/admin`
  prefix

#### Scenario: Both entry points are configured
- **WHEN** the leader unit submits the internal-route config to Traefik
- **THEN** the submitted config SHALL include one router bound to the `web`
  entry point and one router bound to the `websecure` entry point
- **AND** both routers SHALL forward to a service whose loadBalancer points
  to `http://<app>.<model>.svc.cluster.local:<UBUNTU_SSO_SERVER_HTTP_PORT>`

#### Scenario: Non-leader units do not submit config
- **WHEN** the `internal-route` relation becomes ready on a non-leader unit
- **THEN** that unit SHALL NOT call `submit_to_traefik` on the internal-route
  requirer

#### Scenario: Requirer not ready
- **WHEN** the `internal-route` relation has been joined but the
  `TraefikRouteRequirer.is_ready()` returns `False`
- **THEN** the charm SHALL NOT submit any configuration to Traefik for the
  internal route

### Requirement: Independence from the public route

The `internal-route` integration SHALL NOT alter the configuration submitted
to the public Traefik, the workload's environment variables, or the
workload's service configuration files.

#### Scenario: Public route config is unchanged
- **WHEN** the `internal-route` relation is added, changed, or removed
- **THEN** the configuration submitted to the public Traefik via
  `public-route` SHALL be identical to the configuration that would be
  submitted if `internal-route` were absent

#### Scenario: No env-var contribution
- **WHEN** the charm renders environment variables for the workload Pebble
  layer
- **THEN** the `InternalRouteIntegration` SHALL NOT contribute any entry
- **AND** in particular `SSO_ROOT_URL` SHALL remain sourced from the
  `public-route` (or fall back to the in-cluster URL when the public route
  is not ready)

#### Scenario: No service-config contribution
- **WHEN** the charm renders the workload's Django settings file
- **THEN** the `InternalRouteIntegration` SHALL NOT contribute any service
  config key (including `hostnames`)

### Requirement: Relation lifecycle handling

The charm SHALL react to `relation_joined`, `relation_changed`, and
`relation_broken` events on the `internal-route` endpoint to keep the
Traefik configuration in sync with the relation state.

#### Scenario: Joined or changed triggers submission
- **WHEN** an `internal-route` `relation_joined` or `relation_changed` event
  fires AND the requirer is ready AND the unit is leader
- **THEN** the charm SHALL submit the admin-only Traefik configuration to
  the related Traefik unit

#### Scenario: Broken clears submission
- **WHEN** the `internal-route` `relation_broken` event fires
- **THEN** the leader unit SHALL log that the internal-route integration is
  no longer present
- **AND** the charm SHALL NOT raise an exception, regardless of the
  unit's leadership
