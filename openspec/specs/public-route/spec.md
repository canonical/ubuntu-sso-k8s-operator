# public-route Specification

## Purpose

Define the routing contract for the workload's public-facing Traefik
integration — specifically, which request path prefixes the public route
SHALL and SHALL NOT match. Admin endpoints (`/admin*`) are intentionally
excluded so that admin traffic is served exclusively by the
`internal-route` integration.

## Requirements

### Requirement: Public route path-prefix contract

The public-route Traefik configuration SHALL match every request path
EXCEPT those starting with `/admin`. Requests to `/admin*` arriving at the
public Traefik SHALL NOT be forwarded to the workload service.

#### Scenario: Non-admin requests are routed to the workload
- **WHEN** the leader unit submits the public-route configuration to
  Traefik
- **THEN** every router in the submitted configuration SHALL use a rule
  whose path-prefix matcher is ``PathPrefix(`/`)``
- **AND** that rule SHALL be combined with a negative path-prefix matcher
  excluding `/admin` (``!PathPrefix(`/admin`)``), so that paths such as `/`,
  `/login`, `/health`, and `/static/...` continue to match

#### Scenario: Admin requests are not routed by the public route
- **WHEN** the leader unit submits the public-route configuration to
  Traefik
- **THEN** no router in the submitted configuration SHALL match a request
  whose path starts with `/admin`

#### Scenario: Both entry points apply the exclusion symmetrically
- **WHEN** the leader unit submits the public-route configuration to
  Traefik
- **THEN** the router bound to the `web` entry point and the router bound
  to the `websecure` entry point SHALL both apply the
  ``!PathPrefix(`/admin`)`` exclusion
