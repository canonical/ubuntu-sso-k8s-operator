# sso-db-sync Specification

## Purpose

Manage a scheduled Kubernetes CronJob for syncing data between Launchpad and Ubuntu SSO databases, including the secure injection and dynamic synchronization of both database credentials.

## Requirements

### Requirement: Create Sync CronJob via Action

The system SHALL allow an administrator to provision the Launchpad-to-SSO database synchronization CronJob using the `create-sync` Juju action. The action SHALL validate prerequisite data, create the required K8s Secrets, and create the CronJob.

#### Scenario: Successful Provisioning
- **WHEN** the `create-sync` action is executed with valid parameters, and both Launchpad and SSO database configurations are present
- **THEN** the charm creates `sso-db-creds` and `lp-db-creds` K8s Secrets, and a `batch/v1` `CronJob` named `launchpad-sso-sync` in the same namespace.

#### Scenario: Missing Credentials on Provisioning
- **WHEN** the `create-sync` action is executed, but either the Launchpad configuration (`lp_sync_db_secret`) is missing or the SSO database integration is missing
- **THEN** the action fails with a clear error message indicating which credentials are missing, and no resources are created.

### Requirement: Remove Sync CronJob via Action

The system SHALL allow an administrator to cleanly tear down the synchronization CronJob and its associated Secrets using the `remove-sync` Juju action.

#### Scenario: Successful Removal
- **WHEN** the `remove-sync` action is executed
- **THEN** the `batch/v1` `CronJob` named `launchpad-sso-sync` and both K8s Secrets (`sso-db-creds` and `lp-db-creds`) are deleted from the Kubernetes cluster.

### Requirement: Launchpad Credentials Configuration

The system SHALL support configuring the Launchpad database credentials via a Juju secret passed to the `lp_sync_db_secret` configuration option, updating the associated K8s Secret only if the sync feature is active.

#### Scenario: Configuration Updated While Active
- **WHEN** the `lp_sync_db_secret` configuration is set or updated with a valid Juju Secret ID AND the `lp-db-creds` K8s Secret already exists
- **THEN** the charm updates the Kubernetes Secret `lp-db-creds` containing the new Launchpad connection string.

#### Scenario: Configuration Updated While Inactive
- **WHEN** the `lp_sync_db_secret` configuration is updated BUT the `lp-db-creds` K8s Secret does not exist
- **THEN** the charm takes no action regarding the K8s Secret.

### Requirement: SSO Credentials Synchronization

The system SHALL maintain a dedicated Kubernetes Secret for the Ubuntu SSO database credentials based on the `database` integration data, updating it only if the sync feature is active. When database TLS is enabled, the secret SHALL store the CA certificate, the connection string SHALL specify TLS parameters (`sslmode` and `sslrootcert`), and the CronJob SHALL mount the CA certificate at `/etc/postgresql`.

#### Scenario: SSO Database Relation Changed While Active
- **WHEN** the `database` integration provides new or updated credentials AND the `sso-db-creds` K8s Secret already exists
- **THEN** the charm updates the Kubernetes Secret `sso-db-creds` containing the new SSO connection string (and CA certificate if TLS is enabled).

### Requirement: Automatic Cleanup on Charm Removal

The system SHALL automatically remove the synchronization CronJob and associated Secrets when the Ubuntu SSO application is removed.

#### Scenario: Charm Removal
- **WHEN** the Ubuntu SSO Juju application is removed
- **THEN** Kubernetes garbage collection automatically deletes the `launchpad-sso-sync` CronJob and Secrets because they are owned by the Juju Application StatefulSet.
