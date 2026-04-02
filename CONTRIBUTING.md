# Contributing

## Overview

This document explains the processes and practices recommended for contributing
enhancements to
this operator.

- Generally, before developing enhancements to this charm, you should
  consider [opening an issue](https://github.com/canonical/ubuntu-sso-k8s-operator/issues)
  explaining your use case.
- If you would like to chat with us about your use-cases or proposed
  implementation, you can reach us
  at [Discourse](https://discourse.charmhub.io/).
- Familiarising yourself with
  the [Charmed Operator Framework](https://juju.is/docs/sdk) library
  will help you a lot when working on new features or bug fixes.
- All enhancements require review before being merged. Code review typically
  examines
  - code quality
  - test coverage
  - user experience for Juju administrators this charm.
- Please help us out in ensuring easy to review branches by rebasing your pull
  request branch onto the `main` branch. This also avoids merge commits and
  creates a linear Git commit history.

## Developing

You can use the environments created by `tox` for development. It helps install
`pre-commit`, `mypy` type checker, as well as Python dependencies.

```shell
tox devenv .venv
source .venv/bin/activate
```

## Testing

```shell
tox -e fmt           # code formatting
tox -e lint          # code style
tox -e unit          # run unit tests
tox -e integration   # run integration tests
tox                  # runs "fmt", "lint", and "unit" environments
```

## Building

Build the charm using:

```shell
charmcraft pack -v
```

## Deploying

```shell
# Create a model
juju add-model dev

# Enable DEBUG logging
juju model-config logging-config="<root>=INFO;unit=DEBUG"

# Create a YAML file with the following content to provide credentials for Juju to pull the image
cat <<EOF > image.yaml
registrypath: ghcr.io/canonical/ubuntu-sso:<tag>
username: <username>
password: <password>
EOF

# Deploy the charm
juju deploy ./ubuntu-sso_ubuntu@22.04-amd64.charm --resource oci-image=./image.yaml --trust

# Run SMTP server
skaffold dev

# Configure the charm to use the SMTP server
juju config ubuntu-sso smtp_host=mailhog.mailhog.svc.cluster.local smtp_port=1025
```
