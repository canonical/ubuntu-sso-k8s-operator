## MODIFIED Requirements

### Requirement: Admin-only Traefik configuration

When the `internal-route` relation is ready, the charm SHALL submit a
Traefik configuration to the related Traefik unit that routes requests
to the workload's HTTP port (`UBUNTU_SSO_SERVER_HTTP_PORT`) ONLY when
the request path starts with `/admin` OR with `/assets`, on both the
`web` and `websecure` entry points. The `/assets` matcher exists so the
Django admin portal's static resources can be served by the same
internal Traefik as `/admin`.

#### Scenario: Submitted config matches /admin and /assets only
- **WHEN** the leader unit submits the internal-route config to Traefik
- **THEN** every router in the submitted Traefik config SHALL use the
  rule ``PathPrefix(`/admin`) || PathPrefix(`/assets`)``
- **AND** no router SHALL use a rule that matches `/` or any prefix
  other than `/admin` or `/assets`

#### Scenario: Both entry points are configured
- **WHEN** the leader unit submits the internal-route config to Traefik
- **THEN** the submitted config SHALL include one router bound to the
  `web` entry point and one router bound to the `websecure` entry
  point
- **AND** both routers SHALL apply the same
  ``PathPrefix(`/admin`) || PathPrefix(`/assets`)`` rule
- **AND** both routers SHALL forward to a service whose loadBalancer
  points to
  `http://<app>.<model>.svc.cluster.local:<UBUNTU_SSO_SERVER_HTTP_PORT>`

#### Scenario: Non-leader units do not submit config
- **WHEN** the `internal-route` relation becomes ready on a non-leader
  unit
- **THEN** that unit SHALL NOT call `submit_to_traefik` on the
  internal-route requirer

#### Scenario: Requirer not ready
- **WHEN** the `internal-route` relation has been joined but the
  `TraefikRouteRequirer.is_ready()` returns `False`
- **THEN** the charm SHALL NOT submit any configuration to Traefik for
  the internal route

### Requirement: Independence from the public route

The `internal-route` integration SHALL NOT alter the configuration
submitted to the public Traefik and SHALL NOT contribute any
environment variables to the workload. The `internal-route` integration
MAY contribute workload service-config keys, but only under keys
distinct from those owned by the public route (in particular, it SHALL
NOT write to the `hostnames` key contributed by
`PublicRouteIntegration`).

#### Scenario: Public route config is unchanged
- **WHEN** the `internal-route` relation is added, changed, or removed
- **THEN** the configuration submitted to the public Traefik via
  `public-route` SHALL be identical to the configuration that would be
  submitted if `internal-route` were absent

#### Scenario: No env-var contribution
- **WHEN** the charm renders environment variables for the workload
  Pebble layer
- **THEN** the `InternalRouteIntegration` SHALL NOT contribute any
  entry
- **AND** in particular `SSO_ROOT_URL` SHALL remain sourced from the
  `public-route` (or fall back to the in-cluster URL when the public
  route is not ready)

#### Scenario: Internal-route does not overwrite the public hostnames key
- **WHEN** the charm renders the workload's Django settings file with
  both `public-route` and `internal-route` integrations ready
- **THEN** the `hostnames` service-config key contributed by
  `PublicRouteIntegration` SHALL contain the same entries it would
  contain if `internal-route` were absent
- **AND** the `InternalRouteIntegration` SHALL NOT write to the
  `hostnames` key

## ADDED Requirements

### Requirement: Internal-route hostname is added to ALLOWED_HOSTS

When the `internal-route` relation is ready, the charm SHALL ensure that
the internal Traefik's external hostname is included in the workload's
Django `ALLOWED_HOSTS`, so requests routed via the internal Traefik are
accepted by Django (rather than rejected with HTTP 400 "Disallowed
Host"). The contribution SHALL be made through a service-config key
distinct from `hostnames` to avoid the `ChainMap` first-match collision
in `ConfigFile.from_sources`.

#### Scenario: InternalRouteIntegration contributes admin_hostnames
- **WHEN** the `internal-route` requirer is ready and exposes a
  non-empty `external_host`
- **THEN** `InternalRouteIntegration.to_service_configs()` SHALL return
  a mapping whose only entry is `admin_hostnames`, containing a list
  that includes the internal Traefik's external hostname
- **AND** the mapping SHALL NOT contain a `hostnames` entry

#### Scenario: ALLOWED_HOSTS unions hostnames and admin_hostnames
- **WHEN** the charm renders `templates/settings.py.j2` with both
  `hostnames` (from `PublicRouteIntegration`) and `admin_hostnames`
  (from `InternalRouteIntegration`) provided
- **THEN** the rendered `ALLOWED_HOSTS` list SHALL include every entry
  from `hostnames` AND every entry from `admin_hostnames`
- **AND** the rendered file SHALL preserve the existing `ubuntu.com →
  launchpad.net` alias rule for each included hostname

#### Scenario: Template is robust to missing admin_hostnames
- **WHEN** the charm renders `templates/settings.py.j2` without the
  `internal-route` relation (i.e., the `admin_hostnames` key is absent
  from the rendering context)
- **THEN** the template SHALL render successfully without raising a
  Jinja2 `UndefinedError`
- **AND** `ALLOWED_HOSTS` SHALL contain exactly the entries from
  `hostnames`

#### Scenario: Internal-route hostname is removed when relation is broken
- **WHEN** the `internal-route` `relation_broken` event has been
  handled and `InternalRouteIntegration.url` is empty
- **THEN** `InternalRouteIntegration.to_service_configs()` SHALL return
  `{"admin_hostnames": []}` (or omit the internal hostname from that
  list)
- **AND** after the holistic handler re-runs, the workload's rendered
  `ALLOWED_HOSTS` SHALL no longer contain the previous internal
  Traefik external hostname

### Requirement: Internal-route is wired into the workload config sources

The charm SHALL include `InternalRouteIntegration` in the list of
service-config sources passed to `ConfigFile.from_sources` so that the
integration's contribution actually reaches the rendered Django
settings file.

#### Scenario: Internal-route integration appears in config_files
- **WHEN** the operator inspects `UbuntuSSOCharm.config_files`
- **THEN** the `ConfigFile` source list SHALL include
  `self.internal_route_integration` alongside
  `self.public_route_integration`

#### Scenario: Settings file is re-rendered on internal-route changes
- **WHEN** an `internal-route` `relation_joined`, `relation_changed`,
  or `relation_broken` event fires
- **THEN** the charm's holistic handler SHALL run
  `PebbleService.plan(..., *self.config_files)`, which SHALL re-render
  the Django settings file and restart the workload if the file
  content changed
