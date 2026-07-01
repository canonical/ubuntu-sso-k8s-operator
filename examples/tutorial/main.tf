# Create the model for all shared dependencies
resource "juju_model" "core" {
  name = "core"
}

# Create the model for the Ubuntu SSO application
resource "juju_model" "sso" {
  name = "sso"
}

module "lego" {
  depends_on = [juju_model.core]
  source     = "github.com/canonical/lego-operator//terraform?ref=rev132"
  model      = juju_model.core.uuid

  app_name = "lego"
  config = {
    email                   = var.lego_config.email
    plugin                  = "httpreq"
    plugin-config-secret-id = juju_secret.lego_plugin_secret.secret_id
  }
}

# Deploy PostgreSQL in the dependencies model using the official module
module "postgresql" {
  depends_on = [juju_model.core]

  source     = "github.com/canonical/postgresql-k8s-operator//terraform?ref=6bb4c2b"
  juju_model = juju_model.core.uuid
  app_name   = "postgresql"
  channel    = "14/edge"
  base       = "ubuntu@22.04"

  config = {
    plugin_pg_trgm_enable   = true
    plugin_uuid_ossp_enable = true
    plugin_btree_gin_enable = true
  }

  storage_directives = {
    pgdata = "50G"
  }

  constraints = var.constraints
}

# Deploy Redis in the dependencies model (using plain application since no official module exists)
resource "juju_application" "redis" {
  name       = "redis-k8s"
  model_uuid = juju_model.core.uuid

  charm {
    name    = "redis-k8s"
    channel = var.redis.channel
    base    = var.redis.base
  }

  units      = var.redis.units
  config     = var.redis.config
  depends_on = [juju_model.core]
}

# Deploy Traefik in the dependencies model using the official module
module "ingress" {
  depends_on = [juju_model.core]

  source     = "github.com/canonical/traefik-k8s-operator//terraform?ref=rev259"
  model_uuid = juju_model.core.uuid
  app_name   = "ingress"

  channel = "latest/edge"

  config = {
    external_hostname = var.external_hostname
    routing_mode      = var.routing_mode
  }

  constraints = var.constraints
}

# Deploy ingress configurator for the public ingress
module "ingress_configurator" {
  depends_on = [juju_model.core]
  source     = "github.com/canonical/ingress-configurator-operator//terraform?ref=main"

  model_uuid = juju_model.core.uuid
  app_name   = "ingress-configurator"

  channel = var.ingress_configurator.channel
  base    = var.ingress_configurator.base
  units   = var.ingress_configurator.units
  config  = merge(var.ingress_configurator.config, {"hostname": var.external_hostname})
  trust   = true

  constraints = var.constraints
}

# Deploy the Ubuntu SSO charm in the sso model using the local module
module "ubuntu_sso" {
  source = "../../terraform"

  model    = juju_model.sso.uuid
  app_name = "ubuntu-sso"
  channel  = var.ubuntu_sso.channel
  base     = var.ubuntu_sso.base
  units    = var.ubuntu_sso.units
  config   = var.ubuntu_sso.config

  depends_on = [juju_model.sso]

  constraints = var.constraints
}
