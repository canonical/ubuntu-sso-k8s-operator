# database-migration-reconciliation Specification

## Purpose

Reconcile database migrations declaratively within holistic reconciliation and
deliver workload container configuration without gating on external public
ingress integration.

## Requirements

### Requirement: Decoupled Container Configuration Delivery

The charm SHALL render and push workload container configuration files
(`settings.py`, SAML certificates and keys, Database CA certificate) during
holistic reconciliation when prerequisites (peer integration, database
integration, database resource creation, secrets, and valid database SSL mode)
are satisfied, without requiring the public ingress integration to be present.

#### Scenario: Configuration rendered and pushed before public ingress is integrated

- **WHEN** peer integration, database integration, database resources, secrets,
  and container connectivity are ready, but public ingress is not integrated
- **THEN** the charm SHALL render `settings.py` using fallback hostnames
  (`<app>.<model>.svc.cluster.local`) and internal root URLs
- **AND** the charm SHALL push `settings.py` and required certificates to the
  workload container via Pebble
- **AND** `_on_collect_status` SHALL report
  `BlockedStatus("Missing integration public-ingress")`

#### Scenario: Configuration updated when public ingress becomes ready

- **WHEN** public ingress integration becomes ready with an external URL
- **THEN** the charm SHALL re-render `settings.py` with the public ingress
  hostname and root URL
- **AND** push the updated file to the container and restart the workload
  service

### Requirement: Holistic Database Migration Reconciliation

The charm SHALL reconcile database migrations declaratively within the
holistic reconciliation cycle (`_holistic_handler`) whenever container
connectivity, peer integration, and database resources are ready and a version
mismatch indicates migration is needed.

#### Scenario: Leader unit runs migration during holistic reconciliation

- **WHEN** `_holistic_handler` executes on the leader unit with container
  configuration rendered and `migration_needed` evaluating to `True`
- **THEN** the charm SHALL execute `manage.py migrate --no-input` inside the
  workload container
- **AND** upon successful migration, the charm SHALL record the workload
  version in `peer_data` under the relation-specific migration key
- **AND** the charm status SHALL clear any waiting migration status

#### Scenario: Non-leader unit waits for leader migration

- **WHEN** `_holistic_handler` executes on a non-leader unit and
  `migration_needed` is `True`
- **THEN** the charm SHALL NOT execute the migration command
- **AND** `_on_collect_status` SHALL report
  `WaitingStatus("Waiting for leader unit to run the migration")` until the
  leader records the migration version in peer data

#### Scenario: Migration failure leaves peer data unset for retry

- **WHEN** `manage.py migrate` fails during holistic reconciliation
- **THEN** the charm SHALL log the failure and leave the peer data migration
  version unset
- **AND** subsequent charm events or actions SHALL re-attempt migration

#### Scenario: Workload version mismatch triggers migration on upgrade

- **WHEN** the charm or workload image is updated and the new workload version
  differs from the version recorded in peer data
- **THEN** `migration_needed` SHALL evaluate to `True`
- **AND** `_holistic_handler` on the leader unit SHALL execute the migration and
  update peer data

### Requirement: Accurate Migration Readiness Predicates

The `migration_needed` property SHALL evaluate to `False` whenever database
integration or database resources have not yet been created, preventing
false-positive migration waiting statuses.

#### Scenario: No database integration present

- **WHEN** the charm is deployed without a database integration
- **THEN** `migration_needed` SHALL evaluate to `False`
- **AND** `_on_collect_status` SHALL report
  `BlockedStatus("Missing integration database")` without reporting waiting
  for database migration

### Requirement: Database Migration Action Sync and Guardrails

The `run-migration` Juju action SHALL verify that database resources are ready
and ensure container configuration files are rendered and pushed to the
container before executing CLI migration.

#### Scenario: Action executes migration with synchronized config

- **WHEN** `run-migration` is invoked on the leader unit when container and
  database are ready
- **THEN** the charm SHALL plan and push container configuration files
- **AND** execute the database migration command with the specified timeout
- **AND** update `peer_data` with the workload version

#### Scenario: Action fails gracefully when database is not ready

- **WHEN** `run-migration` is invoked before database resources have been
  created
- **THEN** the action SHALL fail with a descriptive error message indicating the
  database resource is not ready
