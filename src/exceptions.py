# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.


class CharmError(Exception):
    """Base class for custom charm errors."""


class PebbleServiceError(CharmError):
    """Error for pebble related operations."""


class CommandLineError(CharmError):
    """Error for command line operations."""


class MigrationError(CommandLineError):
    """Error for database migration."""


class UnverifiedAccountFoundError(CommandLineError):
    """Error for found unverified accounts."""


class KubernetesClientError(CharmError):
    """Error for Kubernetes related operations."""
