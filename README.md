# Charmed Ubuntu SSO Operator

[![Juju](https://img.shields.io/badge/Juju%20-3.6+-%23E95420)](https://github.com/juju/juju)

[![Continuous Integration Status](https://github.com/canonical/ubuntu-sso-k8s-operator/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/canonical/ubuntu-sso-k8s-operator/actions?query=branch%3Amain)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-%23FE5196.svg)](https://conventionalcommits.org)

## Description

This repository contains a Juju charm for deploying
[Ubuntu SSO](https://github.com/canonical/ubuntu-sso) on Kubernetes.

## Usage

Build Ubuntu SSO charm:

```shell
charmcraft pack -v
```

Because Ubuntu SSO image is held privately in the Canonical registry,
you will need to provide credentials for Juju to pull the image.
You can do this by creating a YAML file with the following content:

```yaml
registrypath: ghcr.io/canonical/ubuntu-sso:<tag>
username: <username-to-access-registry>
password: <password-to-access-registry>
```

Deploy Ubuntu SSO charm:

```shell
juju deploy ./ubuntu-sso_ubuntu@22.04-amd64.charm --resource oci-image=./image.yaml --trust
```

Deploy dependency charms:

```shell
juju deploy postgresql-k8s --channel 14/stable --trust
juju deploy redis-k8s --channel edge --trust
juju deploy traefik-k8s public-ingress --channel latest/stable --trust
juju deploy traefik-k8s internal-ingress --channel latest/stable --trust
```

Integrate Ubuntu SSO charm with its required integrations:

```shell
juju integrate ubuntu-sso postgresql-k8s
juju integrate ubuntu-sso redis-k8s
juju integrate ubuntu-sso:public-route public-ingress:traefik-route
juju integrate ubuntu-sso:public-route internal-ingress:traefik-route
```

### Configurations and secrets

Ubuntu SSO charm uses Juju secrets for sensitive settings.

Example: provide reCAPTCHA credentials as a Juju secret and reference it from
charm config:

```shell
juju add-secret recaptcha public-key=<public-key> private-key=<private-key>
juju grant-secret recaptcha ubuntu-sso
juju config ubuntu-sso recaptcha=secret:<secret-id>
```

Other secret-backed charm configs include:

- `crypto_private_key`
- `smtp_auth`
- `lp_api_credentials`
- `google_saml_credentials`

### Actions

Ubuntu SSO charm offers the following Juju actions, including:

- `run-migration`
- `get-secret-key`
- `clean-auth-tokens`
- `clean-sessions`
- `clean-nonces`
- `clean-testdata`
- `check-unverified-accounts`
- `suspend-unverified-accounts`
- `delete-suspended-accounts`

Some actions are intended for application maintenance and can be scheduled
as cron jobs. Please refer to the provided
[example](docs/ubuntu-sso.cron) for more details.

## Integrations

### PostgreSQL

Ubuntu SSO charm requires an integration with
[postgresql-k8s-operator](https://github.com/canonical/postgresql-k8s-operator).

### Cache

Ubuntu SSO charm requires an integration with
[redis-k8s-operator](https://github.com/canonical/redis-k8s-operator).

### Public Ingress (via traefik-route)

Ubuntu SSO charm requires an integration with
[traefik-k8s-operator](https://github.com/canonical/traefik-k8s-operator)
for public ingress routing using the `traefik-route` interface.

### Internal Ingress (via traefik-route)

Ubuntu SSO charm requires an integration with
[traefik-k8s-operator](https://github.com/canonical/traefik-k8s-operator)
for Django admin site routing using the `traefik-route` interface.

## Observability

### Logging

Ubuntu SSO charm can forward logs to Loki or OpenTelemetry collector
through the `loki_push_api` interface:

```shell
juju integrate ubuntu-sso loki
```

### Metrics

Ubuntu SSO charm provides charm config `statsd_hostport` to send StatsD
metrics to a configured host:port. This can be used to integrate with:

- `statsd_exporter` for Prometheus monitoring
- Telegraf or other StatsD-compatible agents for forwarding to various
  backends

```shell
juju config ubuntu-sso statsd_hostport=<host:port>
```

### Error reporting (Sentry)

Currently, Ubuntu SSO does not have built-in support for
distributed tracing. However, it does support error reporting via Sentry
by setting the charm config `raven_sentry_dsn` to send error events to Sentry:

```shell
juju config ubuntu-sso raven_sentry_dsn=<dsn>
```

## Contributing

Please see the
[Juju docs](https://documentation.ubuntu.com/juju/3.6/)
for general guidance on contributing to Juju charms, and refer to
[`CONTRIBUTING.md`](CONTRIBUTING.md) for developer guidance.

## License

This charm is distributed under the Apache Software License, version 2.0.
See [`LICENSE`](LICENSE).
