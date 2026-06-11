# Implementation Tasks

## 1. Template change

- [x] 1.1 In `templates/public-route.j2`, change the rule of
  `juju-{identifier}-root-router` from ``PathPrefix(`/`)`` to
  ``PathPrefix(`/`) && !PathPrefix(`/admin`)``.
- [x] 1.2 Apply the same rule change to
  `juju-{identifier}-root-router-tls` so the `web` and `websecure` entry
  points behave symmetrically.

## 2. Unit tests

- [x] 2.1 Update `tests/unit/test_integrations.py::TestPublicRouteIntegration::test_config_with_url`
  (or add a sibling case) to assert both router rules equal
  `` "PathPrefix(`/`) && !PathPrefix(`/admin`)" ``.
- [x] 2.2 Add an assertion that every public-route router rule contains
  ``!PathPrefix(`/admin`)`` (defence in depth — protects against future
  template edits that drop the exclusion).

## 3. Verify

- [x] 3.1 Run `tox -e fmt`.
- [x] 3.2 Run `tox -e lint`.
- [x] 3.3 Run `tox -e unit` and confirm all tests pass.
- [x] 3.4 Run `openspec validate exclude-admin-from-public-route --strict`
  and confirm it reports the change is valid.
