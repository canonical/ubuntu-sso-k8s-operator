# charm-config-validation Specification

## Purpose

Validate charm configuration options whose legal values form a closed set against a declared schema, block the unit with an actionable message when validation fails, and withhold reconciliation so the workload keeps its last known good configuration.

## Requirements

### Requirement: Declared Configuration Schema

The charm SHALL declare the legal values of every configuration option whose
values form a closed set in a single schema, and SHALL validate the current
configuration against that schema on every Juju event.

#### Scenario: Valid values are accepted

- **WHEN** `db_sslmode` is set to a legal mode (`""`, `disable`, `allow`,
  `prefer`, `require`, `verify-ca`, `verify-full`) and `log_level` is set to a
  legal level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`)
- **THEN** validation SHALL report no error
- **AND** the charm SHALL proceed with holistic reconciliation

#### Scenario: Unset options fall back to declared defaults

- **WHEN** neither `db_sslmode` nor `log_level` is set by the operator
- **THEN** the schema SHALL apply the declared defaults `""` and `INFO`
- **AND** validation SHALL report no error

### Requirement: Blocked Status On Invalid Configuration

The charm SHALL report `BlockedStatus` through the `collect-unit-status` event
whenever the configuration violates the declared schema, and the message SHALL
name every offending option, its rejected value, and the legal values.

#### Scenario: Invalid database SSL mode blocks the unit

- **WHEN** the operator sets `db_sslmode` to an unsupported value such as
  `invalid_sslmode`
- **THEN** the charm SHALL report `BlockedStatus` with a message naming
  `db_sslmode`, the rejected value, and the legal modes

#### Scenario: Invalid log level blocks the unit

- **WHEN** the operator sets `log_level` to an unsupported value such as
  `verbose`
- **THEN** the charm SHALL report `BlockedStatus` with a message naming
  `log_level`, the rejected value, and the legal levels

#### Scenario: Multiple invalid options are reported together

- **WHEN** both `db_sslmode` and `log_level` hold unsupported values
- **THEN** the charm SHALL report a single `BlockedStatus` whose message names
  both options and both rejected values

### Requirement: Reconciliation Withheld While Configuration Is Invalid

The charm SHALL NOT deliver configuration derived from an invalid configuration
to the workload container, so that the workload continues to run its last known
good configuration until the operator supplies a valid value.

#### Scenario: No configuration is pushed while the configuration is invalid

- **WHEN** holistic reconciliation runs with an invalid configuration option
- **THEN** the charm SHALL skip rendering and pushing container configuration
  files
- **AND** the charm SHALL NOT restart the workload service
- **AND** the event SHALL NOT be deferred

#### Scenario: Reconciliation resumes when the configuration is corrected

- **WHEN** the operator replaces an invalid value with a legal one
- **THEN** the charm SHALL render and push container configuration files
- **AND** the charm SHALL report `ActiveStatus` once all other prerequisites are
  satisfied

#### Scenario: Database migration action refuses an invalid configuration

- **WHEN** the `run-migration` action is invoked while the configuration is
  invalid
- **THEN** the action SHALL fail with a message naming the offending option and
  its rejected value
- **AND** the charm SHALL NOT push container configuration files or execute the
  migration command
