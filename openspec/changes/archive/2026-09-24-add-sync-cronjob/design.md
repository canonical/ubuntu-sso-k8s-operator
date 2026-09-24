## Context

The Ubuntu SSO K8s operator currently provides the SSO service, but there's a need to periodically run a data synchronization script (`sync3.py`) from a Launchpad database into the SSO database. This is a batch process that should run as a Kubernetes CronJob. The charm must manage the credentials for both databases securely and provision the CronJob without polluting the main application's state or configuration unnecessarily.

## Goals / Non-Goals

**Goals:**
- Automate the provisioning and teardown of the K8s CronJob via Juju actions.
- Securely supply both SSO and Launchpad database credentials to the CronJob using Kubernetes Secrets.
- Ensure the CronJob survives pod restarts and standard charm upgrades.
- Clean up the CronJob automatically if the charm application is removed.

**Non-Goals:**
- Replacing the python sync script itself.
- Polling or tracking the execution status of individual sync job runs from within the charm.

## Decisions

### 1. Action-Driven Lifecycle
**Decision**: Group the creation of K8s Secrets and the CronJob into the action execution, rather than creating Secrets in the background.
- **`create-sync` Action**: Validates the presence of SSO credentials (via relation) and Launchpad credentials (via config). If both exist, it creates/updates the `sso-db-creds` Secret, the `lp-db-creds` Secret, and the CronJob.
- **`remove-sync` Action**: Deletes the CronJob and both K8s Secrets.
- **Events (`database-relation-changed`, `config-changed`)**: Check if their respective K8s Secret already exists. If it does (meaning the sync feature is currently active), they update the Secret with new data. If it does not exist, they do nothing.

**Rationale**: This prevents namespace pollution (secrets aren't created unless the feature is actively turned on) and provides a cohesive lifecycle for the sync feature.

**Alternatives Considered**:
- *Event-driven secrets*: Creating the secrets automatically during relation/config events. Rejected because it leaves orphaned secrets in the namespace if the sync CronJob is never actually provisioned.
- *Action-driven secrets with Peer Data*: Persisting the Launchpad secret ID in peer data. Rejected because it complicates state management unnecessarily when Kubernetes can act as the source of truth for whether the feature is "active" (i.e. does the secret exist?).

### 2. Launchpad Credentials via Juju Config
**Decision**: Add a new `lp_sync_db_secret` configuration option of type `secret` to the charm.

**Rationale**: This leverages Juju 3's native secret management. It is declarative, secure, and automatically handles the `config-changed` lifecycle without exposing plain text credentials.

### 3. Action Parameters for `create-sync`
**Decision**: The `create-sync` action will accept parameters for `schedule`, `mode`, `image`, and `log-level`.

**Rationale**: These are operational parameters that might need tweaking without requiring a charm config change or an app restart. They map directly to K8s CronJob settings and the Python script's CLI flags.

### 4. Garbage Collection via OwnerReferences
**Decision**: Set the K8s CronJob's and Secrets' `ownerReferences` to point to the Juju Application's StatefulSet.

**Rationale**: This ensures that if the Juju Application is removed (`juju remove-application ubuntu-sso`), Kubernetes will automatically delete the CronJob and Secrets. Pointing to the StatefulSet rather than the Pod ensures the workloads survive normal pod replacements during `juju refresh` upgrades.

## Risks / Trade-offs

- **Risk**: Out-of-band deletion of K8s Secrets breaks auto-healing.
  - **Mitigation**: Acceptable trade-off. Because the charm doesn't track active sync state in peer relation data, if an admin manually deletes the K8s Secret via `kubectl`, future config or relation changes won't recreate it (since the events only update *existing* secrets). The admin would need to re-run `create-sync` to repair the state.

- **Risk**: The admin runs `create-sync` but hasn't configured `lp_sync_db_secret` yet.
  - **Mitigation**: The `create-sync` action handler will validate that the requisite Juju data exists before attempting to provision the CronJob and Secrets, returning a helpful error message if not.

- **Risk**: The admin updates the `lp_sync_db_secret` config while a sync job is actively running.
  - **Mitigation**: Acceptable trade-off. The currently running pod won't see the new credentials, but the next scheduled run will. Since it's a batch job, this is the expected behavior.
