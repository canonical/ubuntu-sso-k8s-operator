# valkey-cache Specification

## Purpose

Provide distributed caching, session storage, and rate limiting integration for the Ubuntu SSO operator using Canonical Valkey instead of Redis.

## Requirements
### Requirement: Valkey Relation Interface Integration

The charm SHALL consume the `cache` relation endpoint using Canonical's
`valkey_client` interface and extract connection parameters and credentials.

#### Scenario: Valkey relation joined and credentials resolved

- **WHEN** the `cache` relation with `valkey_client` interface is active and
  supplies `endpoints` along with valid `secret-user` credentials
- **THEN** `CacheConfig` extracts the read/write endpoint, username, and
  password, and constructs the fully qualified connection URL
  `redis://<username>:<password>@<host>:<port>` (with special characters
  safely URL-encoded)

#### Scenario: Valkey relation with TLS enabled

- **WHEN** the `cache` relation indicates TLS is enabled via `secret-tls`
- **THEN** `CacheConfig` formats the connection URL using the `rediss://`
  scheme and provides the TLS CA certificate if supplied

#### Scenario: Missing or unpopulated cache relation

- **WHEN** the `cache` relation is missing or required relation fields are
  not yet populated
- **THEN** `UbuntuSSOCharm` sets `BlockedStatus("Missing integration cache")`
  and skips rendering invalid configuration to the workload container

### Requirement: Django Cache Configuration Rendering

The charm SHALL render Django settings with cache parameters matching the active
Valkey integration.

#### Scenario: Rendered cache location in settings.py

- **WHEN** `CacheConfig` provides a resolved `cache_location`
- **THEN** `templates/settings.py.j2` populates
  `CACHES['default']['LOCATION'] = ["<cache_location>"]` and Pebble pushes
  the configuration to `/app/django_project/settings.py`

#### Scenario: Cache relation lifecycle events trigger reconciliation

- **WHEN** Valkey relation events (endpoints changed, credentials rotated, or
  relation broken) occur
- **THEN** `UbuntuSSOCharm` triggers holistic reconciliation
  (`_holistic_handler`), re-evaluates charm status, updates container config
  files, and restarts the service if needed

### Requirement: Workload Protocol & Client Compatibility

The charm integration SHALL maintain complete compatibility with the Django
application workload (`canonical/ubuntu-sso`) without requiring Django codebase
modifications.

#### Scenario: Standard Redis client compatibility with Valkey server

- **WHEN** the Django workload uses `django-redis` and `redis-py`
- **THEN** the workload successfully connects to the Valkey cluster over the
  wire and performs caching, session storage, and rate limiting operations
  without error

