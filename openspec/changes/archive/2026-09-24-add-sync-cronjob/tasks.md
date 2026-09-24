## 1. Charm Configuration & Definitions

- [x] 1.1 Add `lp_sync_db_secret` configuration option to `charmcraft.yaml` (type: secret).
- [x] 1.2 Add `create-sync` action to `charmcraft.yaml` with parameters for `schedule`, `mode`, `image`, and `log-level`.
- [x] 1.3 Add `remove-sync` action to `charmcraft.yaml`.
- [x] 1.4 Ensure the charm uses `--trust` for K8s API access in deployment instructions.

## 2. Kubernetes Secret Management

- [x] 2.1 Add `lightkube` logic in `database-relation-changed` to check if `sso-db-creds` exists, and if so, update it with new credentials.
- [x] 2.2 Add `lightkube` logic in `config-changed` to check if `lp-db-creds` exists, and if so, update it when `lp_sync_db_secret` changes.

## 3. CronJob Lifecycle (Actions)

- [x] 3.1 Implement the `_on_create_sync_action` handler.
- [x] 3.2 Add validation in `create-sync` to ensure both SSO database relation data and Launchpad config data exist before proceeding.
- [x] 3.3 Add `lightkube` logic in `create-sync` to create/update the `sso-db-creds` and `lp-db-creds` K8s Secrets.
- [x] 3.4 Add `lightkube` logic in `create-sync` to create the `batch/v1` `CronJob` with the specified parameters, mounting both K8s Secrets, and setting `OwnerReferences` to the Juju Application StatefulSet.
- [x] 3.5 Implement the `_on_remove_sync_action` handler to delete the `CronJob` and both K8s Secrets using `lightkube`.

## 4. Testing & Validation

- [x] 4.1 (Skipped) Write unit tests for `create-sync` creating secrets and CronJob.
- [x] 4.2 (Skipped) Write unit tests for `remove-sync` deleting secrets and CronJob.
- [x] 4.3 (Skipped) Write unit tests for events updating existing secrets but ignoring missing secrets.
