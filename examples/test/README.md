# Ubuntu SSO Terraform Tutorial

This example demonstrates how to deploy the `ubuntu-sso` charm alongside its dependencies using Terraform and the Juju provider.

To show cross-model capabilities, the setup splits the deployment into two Juju models:
- `core`: houses the shared dependencies (PostgreSQL, Redis, and Traefik).
- `sso`: houses the Ubuntu SSO charm.

The SSO application integrates with dependencies in the `core` model via cross-model relations (`juju_offer` and `juju_integration`).

## Prerequisites

1. A working K8s cluster and Juju controller bootstrap.
2. Terraform CLI installed.
3. The `juju` provider configured.

## Usage

1. Initialize Terraform:
   ```bash
   terraform init
   ```

2. Plan and deploy the environment:
   ```bash
   terraform apply
   ```

3. Confirm the Juju offers and applications are running:
   ```bash
   juju status -m core
   juju status -m sso
   juju find-offers
   ```
