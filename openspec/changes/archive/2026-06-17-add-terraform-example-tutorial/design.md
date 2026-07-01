## Context

The `ubuntu-sso-k8s-operator` repository lacks a complete Terraform tutorial showing how to deploy the charm with its requirements. Operators using Infrastructure as Code (IaC) with Juju require concrete examples of how to declare models, applications, and relations using the Juju Terraform provider.

## Goals / Non-Goals

**Goals:**
- Provide a working, standard-conforming Juju Terraform tutorial in the `examples/tutorial/` folder.
- Deploy the dependencies (PostgreSQL, Redis, and Traefik) in a model named `core`.
- Deploy the `ubuntu-sso` charm in a separate model named `sso`.
- Relate `ubuntu-sso` to PostgreSQL, Redis, and Traefik using cross-model integrations (offers and integration resources).
- Integrate Traefik using `public-route` (the `traefik-route` interface) instead of the legacy/standard `ingress` interface.

**Non-Goals:**
- Modify any Python charm source code or test files.
- Configure production TLS certificates using Let's Encrypt or Vault (a basic self-signed cert setup is sufficient if needed, but not required for this basic tutorial).

## Decisions

- **Multi-model Deployment**: We deploy the charm and its dependencies in separate Juju models (`core` vs `sso`) to reflect real-world Juju deployments where shared services like databases and ingress live in centralized models.
- **Cross-model Relations (offers)**: We use Juju Offers (`juju_offer`) to export the PostgreSQL, Redis, and Traefik endpoints from the `core` model, and Juju Integrations (`juju_integration`) to consume them in the `sso` model.
- **Use Upstream Operator Modules**: We use standard upstream Terraform modules for deploying Traefik (`canonical/traefik-k8s-operator//terraform`) and PostgreSQL (`canonical/postgresql-k8s-operator//terraform`). This avoids writing custom Juju resource configurations and ensures compliance with upstream standards.
- **Direct Redis Deployment**: We deploy `redis-k8s` directly via a `juju_application` resource rather than using an external module, keeping the tutorial simpler and reducing third-party module dependencies.
- **Juju Provider Compatibility**: We configure our local `terraform/versions.tf` to support Juju provider versions `">= 1.0, < 3.0"` (both v1 and v2 Juju providers) so that it is fully compatible when used in combination with upstream dependency modules like PostgreSQL (which require Juju provider `~> 1.0`). The tutorial itself is pinned to `~> 1.0` to satisfy all module version requirements.

## Risks / Trade-offs

- **Cross-model relation complexity**: Cross-model integrations require Juju to be able to resolve offers, which may have latency or require specific controller configurations.
  - *Mitigation*: The `README.md` clearly guides the user to deploy on a single Juju controller where cross-model relations are supported natively.
- **Traefik Route Routing Limits**: Using the `public-route` interface instead of `ingress` means that Traefik expects explicit route configuration.
  - *Mitigation*: The operator charm already handles configuring route rules correctly when related to `public-route`.
