# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from pathlib import PurePath

# Charm constants
DATABASE_NAME = "identityprovider"
WORKLOAD_CONTAINER = "ubuntu-sso"
WORKLOAD_SERVICE = "sso"
PEBBLE_CHECK_NAME = "liveness"

# Application constants
UBUNTU_SSO_SERVER_HTTP_PORT = 8000
CONFIG_DIR_PATH = PurePath("/app/django_project/")
CONFIG_FILE_PATH = CONFIG_DIR_PATH / "settings.py"

# Integration constants
PEER_INTEGRATION_NAME = "peer"
DATABASE_INTEGRATION_NAME = "database"
INGRESS_INTEGRATION_NAME = "ingress"
PUBLIC_ROUTE_INTEGRATION_NAME = "public-route"
INTERNAL_ROUTE_INTEGRATION_NAME = "internal-route"
CACHE_INTEGRATION_NAME = "cache"
LOGGING_INTEGRATION_NAME = "logging"
