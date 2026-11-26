# Proposal: add-istio-ingress-route

## Why

To integrate with Istio Ingress Gateway (`istio-ingress-k8s`) on Kubernetes, the
Ubuntu SSO charm needs to support the `istio_ingress_route` interface alongside
its existing `ingress` interface (`public-ingress` and `internal-ingress`). The
standard `ingress` interface cannot express custom path prefixes, exact path
matches, or regular-expression route rules needed when exposing Ubuntu SSO's
public endpoints or isolating admin endpoints through a Gateway API ingress.

## What Changes

- Add `charmlibs-interfaces-istio-ingress-route` as a Python dependency in
  `pyproject.toml` and lock it in `uv.lock`.
- Add optional `public-route` and `internal-route` `requires` endpoints
  (`interface: istio_ingress_route`, `limit: 1`) in `charmcraft.yaml`, and
  change `public-ingress` (`interface: ingress`) from `optional: false` to
  `optional: true`.
- Implement `PublicRouteIntegration` and `InternalRouteIntegration` adapters
  alongside `PublicEndpointIntegration` and `InternalEndpointIntegration`
  facades in `src/integrations.py`, keeping all `istio_ingress_route` internals
  encapsulated away from `src/charm.py` and preserving `ChainMap` compatibility.
- Enforce mutual exclusion in `src/utils.py` and `src/charm.py`:
  - At least one of `public-ingress` or `public-route` is required
    (`BlockedStatus` when neither is integrated).
  - Integrating both `public-ingress` and `public-route` simultaneously results
    in `BlockedStatus` and skips reconciliation.
  - Integrating both `internal-ingress` and `internal-route` simultaneously
    results in `BlockedStatus` and skips internal route submission and
    `admin_hostnames` updates.
- Configure `public-route` to expose Ubuntu SSO's public web, OpenID, SAML,
  static asset, and REST API routes (including root `/` and 16-character
  transaction token regex routes) on port `8000`, while excluding `/admin` and
  `/preflight`.
- Configure `internal-route` to expose `/admin` and `/assets` on port `8000`
  for Django admin site routing, contributing `admin_hostnames` to Django
  `ALLOWED_HOSTS`.
- Submit `IstioIngressRouteConfig` as a post-gate outbound sink inside
  `_holistic_handler` (observing both `relation_joined` and
  `requirer.on.ready`), dynamically selecting listener port `443` when
  `tls_enabled` is true and `80` otherwise.
- Expose `public-route` and `internal-route` in `terraform/outputs.tf`.

## Capabilities

### New Capabilities

- `istio-public-route`: Public `istio_ingress_route` integration
  (`public-route`), `HTTPRoute` path-matching contract for Ubuntu SSO's public
  endpoints, TLS-aware listener selection, `SSO_ROOT_URL` and `hostnames`
  derivation, and mutually exclusive coexistence with `public-ingress`.
- `istio-internal-route`: Internal `istio_ingress_route` integration
  (`internal-route`), admin-only `/admin` and `/assets` routing,
  `admin_hostnames` contribution to `ALLOWED_HOSTS`, and mutually exclusive
  coexistence with `internal-ingress`.

### Modified Capabilities

- None.

## Impact

- **Charm metadata and dependencies**: `charmcraft.yaml`, `pyproject.toml`,
  `uv.lock`
- **Charm source**: `src/constants.py`, `src/utils.py`, `src/integrations.py`,
  `src/charm.py`
- **Terraform module**: `terraform/outputs.tf`
- **Tests**: Unit tests in `tests/unit/test_integrations.py`,
  `tests/unit/test_utils.py`, and `tests/unit/test_charm.py`
