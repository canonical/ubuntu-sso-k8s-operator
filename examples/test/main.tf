# Create the model for the Ubuntu SSO application
data "juju_model" "sso" {
  uuid = var.model_uuid
}

# Deploy Redis in the dependencies model (using plain application since no official module exists)
resource "juju_application" "redis" {
  name       = "redis-k8s"
  model_uuid = data.juju_model.sso.uuid

  charm {
    name    = "redis-k8s"
    channel = var.redis.channel
    base    = var.redis.base
  }

  units  = var.redis.units
  config = var.redis.config
}

# Deploy Traefik in the dependencies model using the official module
module "ingress" {

  source     = "github.com/canonical/traefik-k8s-operator//terraform?ref=rev259"
  model_uuid = data.juju_model.sso.uuid
  app_name   = "ingress"

  channel = "latest/edge"

  config = {
    external_hostname = var.external_hostname
    routing_mode      = var.routing_mode
  }

  constraints = var.constraints
}

module "internal_ingress" {

  source     = "github.com/canonical/traefik-k8s-operator//terraform?ref=rev259"
  model_uuid = data.juju_model.sso.uuid
  app_name   = "internal-ingress"

  channel = "latest/edge"

  config = {
    external_hostname = var.internal_hostname
    routing_mode      = var.routing_mode
  }

  constraints = var.constraints
}

# Deploy ingress configurator for the public ingress
module "ingress_configurator_public" {
  source = "github.com/canonical/ingress-configurator-operator//terraform?ref=main"

  model_uuid = data.juju_model.sso.uuid
  app_name   = "ingress-configurator-public"

  channel = var.ingress_configurator.channel
  base    = var.ingress_configurator.base
  units   = var.ingress_configurator.units
  config  = merge(var.ingress_configurator.config, {"hostname": var.external_hostname})
  trust   = true

  constraints = var.constraints
}

# Deploy ingress configurator for the internal ingress
module "ingress_configurator_internal" {
  source = "github.com/canonical/ingress-configurator-operator//terraform?ref=main"

  model_uuid = data.juju_model.sso.uuid
  app_name   = "ingress-configurator-internal"

  channel = var.ingress_configurator.channel
  base    = var.ingress_configurator.base
  units   = var.ingress_configurator.units
  config  =  merge(var.ingress_configurator.config, {"hostname": var.internal_hostname})
  trust   = true

  constraints = var.constraints
}

# Deploy the Ubuntu SSO charm in the sso model using the local module
module "ubuntu_sso" {
  source = "../../terraform"

  model    = data.juju_model.sso.uuid
  app_name = "ubuntu-sso"
  channel  = var.ubuntu_sso.channel
  base     = var.ubuntu_sso.base
  units    = var.ubuntu_sso.units
  config   = var.ubuntu_sso.config

  constraints = var.constraints
}
