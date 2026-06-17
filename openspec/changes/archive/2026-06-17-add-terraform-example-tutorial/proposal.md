## Why

There is a Juju Terraform module defined for `ubuntu-sso` but no complete examples or tutorials showing how to deploy it with its dependencies (PostgreSQL, Redis, and Traefik) across multiple models. Having a complete tutorial directory helps operators understand how to deploy and integrate the charm correctly using Infrastructure as Code (IaC).

## What Changes

- Add a new `examples/tutorial/` folder.
- Add `providers.tf` declaring Juju provider requirement (`~> 2.0`).
- Add `variables.tf` specifying configuration values for the models and applications.
- Add `main.tf` to define Juju models (`sso` and `core`) and deploy `ubuntu-sso` along with PostgreSQL, Redis, and Traefik.
- Add `integrations.tf` to define `juju_offer` and `juju_integration` resources for cross-model relations.
- Add `README.md` explaining prerequisites and deployment commands.

## Capabilities

### New Capabilities

*(None. This change only adds documentation/examples and does not change the operator charm behavior or code).*

### Modified Capabilities

*(None. No existing charm requirement changes).*

## Impact

- **Affected folders**: Creates `examples/tutorial/` directory.
- **Affected code**: None. The charm codebase remains unchanged.
- **Dependencies**: Adds dependencies in the Terraform configuration pointing to upstream modules for `postgresql-k8s` and `traefik-k8s` operators, and deploying `redis-k8s` directly.
