# Canonical Charmed Operator Review Reference

Use this checklist alongside `references/python.md` when reviewing Juju charm
repositories (`charmcraft.yaml`, `src/charm.py`, `tests/unit/`,
`tests/integration/`, `lib/charms/`). Read the repo's `AGENTS.ARCHITECTURE.md`,
`AGENTS.DESIGN.md`, `AGENTS.TESTING.md`, and `charmcraft.yaml` if present.

## 1. Holistic Reconciliation and Orchestration

- Verify the charm follows holistic state reconciliation: events converge all
  workload sinks (Pebble layers, config files, env vars, outbound relation
  databags) from current Juju sources rather than maintaining fragile per-event
  delta state.
- Check layering boundaries: orchestration (`charm.py`) should wire adapters and
  services without embedding workload business logic or direct `ops.pebble` /
  `relation.data` manipulation inside domain helpers.
- Verify no manual edits were made under vendored `lib/charms/` directories
  (flag any direct edits to vendored charm libraries as **BLOCKING**).

## 2. Juju Lifecycle, Status, and Leadership

- Check leadership guards (`self.unit.is_leader()`) before writing application
  databags, managing shared cluster resources, or mutating peer-shared state.
- Verify unit/app statuses (`ActiveStatus`, `MaintenanceStatus`, `BlockedStatus`,
  `WaitingStatus`) accurately reflect missing integrations, invalid config, or
  unready containers instead of silently succeeding or crashing.
- Check `collect_unit_status` / `collect_app_status` patterns (if used) so status
  evaluation does not hide blocking errors.
- Check `on.stop`, `on.remove`, and `relation-broken` handlers for safe cleanup
  and idempotency when relations or secrets are absent.

## 3. Pebble, Containers, and Secrets

- Verify Pebble container readiness checks (`container.can_connect()`) occur
  before `push`, `pull`, `exec`, `add_layer`, or `replan`.
- Check Pebble `exec` calls for explicit timeouts, stderr capture, and proper
  `ExecError` handling.
- Verify Juju Secrets (`model.get_secret`, `SecretNotFoundError`,
  `secret.get_content(refresh=True)`) handle missing/revoked secrets cleanly and
  never leak secret values into unit status messages, relation databags, or logs.
- Check Kubernetes charm metadata in `charmcraft.yaml` (storage mounts, ports,
  container names, OCI image resources, Juju version constraints) stays aligned
  with `src/charm.py` references.

## 4. Testing (`ops.testing` and `jubilant`)

- Verify charm event handlers and status transitions are tested using
  `ops.testing` (`Harness` deprecated in newer Ops stacks — prefer `ops.testing`
  `Context` / `State` if the repo targets modern Ops).
- Check that integration tests (`jubilant` / `pytest`) avoid hardcoded sleeps,
  clean up deployed state, and test actual relation/config flows.
- Check that config/action/relation schema changes are reflected in
  `charmcraft.yaml`, `README.md`, and architecture docs.
