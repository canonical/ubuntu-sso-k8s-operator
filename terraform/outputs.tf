# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

output "app_name" {
  description = "The Juju application name"
  value       = juju_application.application.name
}

output "requires" {
  description = "The Juju integrations that the charm requires"
  value = {
    database         = "database"
    public-ingress   = "public-ingress"
    public-route     = "public-route"
    internal-ingress = "internal-ingress"
    internal-route   = "internal-route"
    cache            = "cache"
    logging          = "logging"
  }
}
