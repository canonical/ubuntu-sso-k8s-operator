# Design: Charm Configuration Validation

## Context

`UbuntuSSOCharm` declares 40 configuration options in `charmcraft.yaml`. Juju
enforces only the declared scalar type of each option, and the Charmcraft
configuration schema supports nothing beyond `type`, `default`, and
`description` — there is no enum, range, or pattern vocabulary, unlike
`actions.params`, which accepts JSON Schema. Value validation therefore has to
happen inside the charm.

Exactly two options have a closed set of legal values:

- `db_sslmode` (`charmcraft.yaml:57-66`) — validated today by
  `VALID_DB_SSLMODES` (`src/constants.py:17-24`), `db_sslmode_is_valid`
  (`src/utils.py:73-75`), membership in `NOOP_CONDITIONS`
  (`src/utils.py:78-84`), and a bespoke status message
  (`src/charm.py:346-353`).
- `log_level` (`charmcraft.yaml:240-245`) — documents `DEBUG`, `INFO`,
  `WARNING`, `ERROR`, `CRITICAL`, but no code enforces it. The raw value is
  delivered to the workload as `DJANGO_LOG_LEVEL` by `CharmConfig.to_env_vars`
  (`src/configs.py:218-219`).

Relevant constraints:

- `charm.py` contains only Juju event and action handlers; transformation
  belongs in the adapter layer (`AGENTS.DESIGN.md:154-156`).
- `src/utils.py` is a Foundation-layer module and must not import the Adapter
  layer (`AGENTS.DESIGN.md:5-31`). Existing predicates such as
  `secrets_is_ready` and `database_resource_is_created` (`src/utils.py:61-70`)
  read attributes off the charm instead, using a `TYPE_CHECKING` import.
- Unit status is set exclusively through `collect-unit-status`
  (`src/charm.py:131`, `319-364`); no module assigns `unit.status` directly.
- `pydantic>=2.0,<3.0` is already a declared runtime dependency
  (`pyproject.toml:14`), pulled in for the vendored Traefik library, and is
  unused in `src/`.

## Goals / Non-Goals

**Goals:**

- Declare the legal values of `db_sslmode` and `log_level` exactly once, in
  typed form.
- Close the `log_level` validation gap using the same mechanism.
- Report every invalid option in one actionable `BlockedStatus` through the
  existing `collect-unit-status` handler.
- Keep an invalid configuration from reaching the workload, on both the
  reconciliation path and the `run-migration` action path.
- Delete the hand-rolled `db_sslmode` validation artefacts.

**Non-Goals:**

- Validating the other 38 options (numeric ranges, `host:port` shapes, URL and
  email shapes, Kubernetes quantity patterns, the `content_type: python`
  literals, or the required fields of secret contents). Those are separate
  concerns and are deliberately out of scope.
- Generating `charmcraft.yaml` from the schema, or asserting parity between the
  two declarations.
- Using `errors='blocked'` from `ops.CharmBase.load_config`.
- Changing `charmcraft.yaml`, the Jinja template, or any Juju-facing interface.

## Decisions

### Decision 1: Declare legal values as Pydantic `Literal` fields

- **Choice**: add a Pydantic model to `src/configs.py`, next to the
  `CharmConfig` adapter that owns the charm-configuration concept:

  ```python
  DbSslMode: TypeAlias = Literal[
      "", "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
  ]
  LogLevel: TypeAlias = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


  class ConstrainedConfig(BaseModel):
      """The charm configuration options restricted to a fixed set of values."""

      db_sslmode: DbSslMode = ""
      log_level: LogLevel = "INFO"
  ```

- **Rationale**: the legal values live in the type, so adding a constrained
  option is one field rather than a constant, a predicate, and a status message.
  Pydantic generates the "legal values" prose itself, so the message cannot
  drift from the declaration. Pydantic is already a runtime dependency, and
  modelling charm configuration with Pydantic is the approach documented in the
  ops "Manage configuration" how-to. The field defaults mirror the
  `charmcraft.yaml` defaults, satisfying the requirement that unset options fall
  back to declared defaults. The type aliases keep field lines inside the
  99-character limit enforced by `ruff format`.
- **Alternatives Considered**:
  - *A `dict[str, frozenset[str]]` table in `src/constants.py` with a generic
    predicate*: comparable size and no new import, but it only ever expresses
    set membership, and the message assembly lands in `charm.py`, which is meant
    to hold handlers only.
  - *Keep `VALID_DB_SSLMODES` and add a second constant plus a second predicate
    for `log_level`*: duplicates the pattern this change exists to remove.

### Decision 2: Build the model from `ConfigData`, not `CharmBase.load_config`

- **Choice**: validate inside the adapter with
  `ConstrainedConfig(**self._config)`, leaving `CharmConfig.__init__`
  unchanged.
- **Rationale**: for this schema, every feature `load_config` adds is inert. Its
  dash-to-underscore mapping is unnecessary because all options are already
  snake_case; its `secret`-to-`ops.Secret` conversion never runs because the
  model declares no `secret`-typed field and `load_config` skips non-field keys
  before converting; and its unknown-key filtering duplicates Pydantic's default
  `extra='ignore'`. With `errors='raise'`, `load_config` reduces to constructing
  the model from `self.config`. Meanwhile it is a `CharmBase` method, so routing
  validation through it would force the adapter to hold the charm, and the
  validation tests would have to move from plain dictionaries into Scenario
  contexts — `create_autospec(CharmBase)` cannot help, because a mocked
  `load_config` would never validate. `AGENTS.TESTING.md:73` reserves Scenario
  for `charm.py` and expects supporting modules to be tested directly.
- **Alternatives Considered**:
  - *`errors='blocked'` in `__init__`*: the one genuinely valuable `load_config`
    feature, rejected because it assigns `unit.status` directly and aborts
    dispatch. That bypasses `_on_collect_status`, hides every other status such
    as a missing integration, emits Pydantic's multi-line message including an
    `errors.pydantic.dev` URL, and — because it aborts with exit code 0 — makes
    all nine actions report success while doing nothing.
  - *`CharmConfig(charm, secret_resolver)` calling `load_config`*: uses the
    documented API, but changes the adapter constructor at `src/charm.py:114`,
    reworks the three existing `TestCharmConfig` tests, and couples the adapter
    to the charm object.
  - *A separate `ConfigValidator(charm)` adapter calling `load_config`*: leaves
    `CharmConfig` untouched, but splits one Juju concept across two classes,
    against `AGENTS.DESIGN.md:33-39`.
  - Reconsider `load_config` if the schema ever needs `secret`-typed or dashed
    options, where the lazy `ops.Secret` conversion is real value.

### Decision 3: Surface one error through the existing gate and status handler

- **Choice**: expose the result as a cached property on the adapter, read it
  from a Foundation-layer predicate, and report it once in
  `_on_collect_status`:

  ```python
  # src/configs.py — on CharmConfig
  @cached_property
  def error(self) -> str | None:
      try:
          ConstrainedConfig(**self._config)
      except ValidationError as e:
          return "; ".join(f"{err['loc'][0]}={err['input']!r}: {err['msg']}" for err in e.errors())

      return None


  # src/utils.py
  def charm_config_is_valid(charm: "UbuntuSSOCharm") -> bool:
      return charm.charm_config.error is None


  # src/charm.py — in _on_collect_status
  if error := self.charm_config.error:
      event.add_status(BlockedStatus(f"Invalid configuration: {error}"))
  ```

- **Rationale**: `charm_config_is_valid` replaces `db_sslmode_is_valid` in
  `NOOP_CONDITIONS`, so the existing gate withholds reconciliation with no new
  control flow, and because that gate returns early without deferring, no event
  is queued for retry while the configuration is broken. The predicate reads an
  attribute off the charm exactly like `secrets_is_ready`, so Foundation still
  does not import Adapters. Status remains the sole responsibility of
  `collect-unit-status`, and joining all Pydantic errors into one message means
  an operator who made two mistakes learns about both at once — necessary
  because `collect-unit-status` surfaces only the highest-priority status. The
  property is cached because both `_on_collect_status` and `_holistic_handler`
  read it within a single hook.
- **Alternatives Considered**:
  - *Validate in each consumer*: re-implements the gate and produces
    inconsistent messages.
  - *Report one status per offending option*: only the highest-priority status is
    shown, so the second option would stay hidden until the first was fixed.

### Decision 4: Fail the `run-migration` action on an invalid configuration

- **Choice**: guard `_on_run_migration_action` before it plans:

  ```python
  if error := self.charm_config.error:
      event.fail(f"Invalid configuration: {error}")
      return
  ```

- **Rationale**: the action calls
  `self._pebble_service.plan(self._pebble_layer, *self.config_files)`
  (`src/charm.py:421`), bypassing `NOOP_CONDITIONS`. Without the guard, an
  operator running the action while the configuration is invalid would push a
  `settings.py` rendered from a rejected value and restart the workload,
  defeating the gate. The guard matches the action's existing fail-fast checks
  (`src/charm.py:404-418`).

### Decision 5: Teach the mypy pre-commit hook about Pydantic

- **Choice**: add `pydantic` to `additional_dependencies` of the `mirrors-mypy`
  hook (`.pre-commit-config.yaml:39-44`).
- **Rationale**: the hook runs mypy in an isolated environment, and `pydantic`
  is absent from the `ignore_missing_imports` overrides in
  `pyproject.toml:137-139`, unlike `ops.*`, `jinja2.*`, and `lightkube.*`. The
  first `import pydantic` in `src/` would otherwise fail the hook with
  `import-not-found`. Pydantic ships `py.typed`, so installing it gives real
  checking rather than silencing the import. Its mypy plugin is unnecessary for
  `Literal` fields.
- **Alternatives Considered**:
  - *Add a `pydantic.*` `ignore_missing_imports` override*: silences the error
    but forfeits type checking of the schema, which is the point of declaring
    it.

## Risks / Trade-offs

- **[Risk] A unit whose `log_level` is already invalid becomes blocked on
  upgrade**: the value is accepted today and rejected afterwards.
  - *Mitigation*: reconciliation is withheld rather than reversed, so the
    workload keeps running its current `settings.py` and is not restarted; the
    status message names the option and the rejected value, and setting a legal
    level clears it immediately. Called out in the change description for the
    release notes.
- **[Risk] The reworded `BlockedStatus` message breaks anything matching on the
  previous string**: the message changes from
  `Invalid 'db_sslmode' config: 'x'. Must be one of ...` to
  `Invalid configuration: db_sslmode='x': Input should be ...`.
  - *Mitigation*: the option name and the rejected value both remain in the
    message; the two existing unit tests at `tests/unit/test_charm.py:669-727`
    are updated as part of this change.
- **[Risk] Pydantic wording changes across versions bumped by Renovate**:
  assertions on the full sentence would be brittle.
  - *Mitigation*: tests assert on the option name and the rejected value, not on
    Pydantic's phrasing.
- **[Trade-off] The legal values are now stated twice**: in the `Literal`
  aliases and in the `charmcraft.yaml` descriptions that operators read on
  Charmhub.
  - *Accepted*: keeping the descriptions is worth more to operators than
    enforcing parity, and generating `charmcraft.yaml` from the schema is an
    explicit non-goal.

## Migration Plan

No data or relation migration. The charm is upgraded in place; no operator action
is required unless `db_sslmode` or `log_level` already holds an illegal value, in
which case the unit reports `BlockedStatus` naming the option and clears once a
legal value is set. Rollback is a charm revision downgrade, which restores the
previous permissive behaviour for `log_level`.

## Open Questions

- Should `CharmBase.load_config` be adopted if this schema later grows
  `secret`-typed or dashed options, where its lazy `ops.Secret` conversion
  becomes genuinely useful? Deferred until such an option exists.
