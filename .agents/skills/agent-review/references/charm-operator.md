# Canonical Charmed Operator Review Reference

Use this lens alongside `references/python.md` when reviewing Juju charms
(`charmcraft.yaml`, `src/charm.py`, `tests/unit/`, `tests/integration/`,
`lib/charms/`). Read `AGENTS.ARCHITECTURE.md`, `AGENTS.DESIGN.md`,
`AGENTS.TESTING.md`, and `charmcraft.yaml` if present.

## Holistic Reconciliation and Layering

- Verify events converge all workload sinks (Pebble layers, config files, env
  vars, outbound relation databags) from current Juju sources rather than
  relying on fragile per-event delta state.
- Check layer boundaries: `charm.py` orchestrates adapters and services
  without embedding workload business logic or leaking `ops.pebble` / raw
  relation databag calls into lower layers.
- Flag any manual edits to vendored charm libraries under `lib/charms/` as
  **BLOCKING** (they must be updated via `charmcraft fetch-lib`).

## Juju Lifecycle, Leadership, and Status

- Verify `self.unit.is_leader()` guards protect application databag writes,
  shared cluster operations, and peer-shared state mutations.
- Check that unit and application statuses (`ActiveStatus`, `BlockedStatus`,
  `WaitingStatus`, `MaintenanceStatus`) accurately reflect missing integrations,
  invalid config, or unready containers.
- Check `collect_unit_status` / `collect_app_status` logic so lower-priority
  statuses never mask genuine blocking conditions.
- Check `stop`, `remove`, and `relation-broken` handlers for idempotent cleanup
  when peers, relations, or secrets are already gone.

## Pebble, Containers, and Secrets

- Verify `container.can_connect()` is checked before `push`, `pull`, `exec`,
  `add_layer`, or `replan`.
- Check Pebble `exec` calls for explicit timeouts, stderr handling, and
  `ExecError` recovery.
- Verify Juju Secrets (`get_secret`, `SecretNotFoundError`,
  `get_content(refresh=True)`) handle missing or revoked secrets gracefully and
  never leak secret values into status messages, databags, or logs.
- Check `charmcraft.yaml` definitions (containers, storage, ports, resources,
  Juju constraints) remain consistent with `src/charm.py`.

## Testing and Docs

- Verify unit tests cover event handlers and failure transitions using
  `ops.testing` (`Context` / `State`) rather than deprecated `Harness` where
  the repo targets modern Ops.
- Check integration tests (`jubilant` / `pytest`) avoid arbitrary sleeps and
  exercise real relation/config flows.
- Check config, action, or relation schema changes stay documented in
  `charmcraft.yaml`, `README.md`, and architecture docs.
