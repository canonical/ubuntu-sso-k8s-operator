## Why

Currently, there is an out-of-band Python script that syncs data from the Launchpad database to the Ubuntu SSO database. To automate and manage this process reliably within the Kubernetes environment, we need the Ubuntu SSO charm to natively provision and manage a Kubernetes CronJob that runs this sync script.

## What Changes

- Add a new Juju configuration option (`lp_sync_db_secret`) to securely accept Launchpad database credentials via a Juju Secret ID.
- Create Juju actions (`create-sync` and `remove-sync`) to explicitly control the lifecycle of the K8s CronJob.
- Implement a decoupled reconciliation architecture where K8s Secrets (`sso-db-creds` and `lp-db-creds`) are updated dynamically via relation and config events, while the CronJob itself is provisioned or removed via actions.
- Use Kubernetes `OwnerReferences` tied to the Juju Application (StatefulSet) to ensure the CronJob is correctly garbage-collected when the charm is removed, and survives standard charm upgrades.

## Capabilities

### New Capabilities

- `sso-db-sync`: The ability to manage a scheduled Kubernetes CronJob for syncing data between Launchpad and Ubuntu SSO databases, including the secure injection of both database credentials.

### Modified Capabilities

- *(None)*

## Impact

- **charmcraft.yaml**: Will require a new `config` option and new `actions`.
- **src/charm.py** (and related modules): Will be updated to include event handlers for the new config and actions, as well as `lightkube` integration to create the K8s Secrets and CronJob.
- **Kubernetes Cluster**: Will run an additional `batch/v1` `CronJob` and hold new `Secret` resources in the deployed namespace.
