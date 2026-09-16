# Create the model for the Ubuntu SSO application
data "juju_model" "sso" {
  uuid = var.model_uuid
}

# Deploy Valkey in the dependencies model (using plain application since no official module exists)
resource "juju_application" "valkey" {
  name       = "valkey"
  model_uuid = data.juju_model.sso.uuid

  charm {
    name    = "valkey"
    channel = var.valkey.channel
    base    = var.valkey.base
  }
  trust = true
  
  units  = var.valkey.units
  config = var.valkey.config
}

# Deploy ingress configurator for the public ingress
module "ingress_configurator_public" {
  source = "github.com/canonical/ingress-configurator-operator//terraform?ref=main"

  model_uuid = data.juju_model.sso.uuid
  app_name   = "ingress-configurator-public"

  channel = var.ingress_configurator.channel
  base    = var.ingress_configurator.base
  units   = var.ingress_configurator.units
  config = merge(var.ingress_configurator.config,
    {
      "hostname" : var.external_hostname
      "deny-paths" : "/admin"
  })
  trust = true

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
  config = merge(var.ingress_configurator.config,
    {
      "hostname" : var.internal_hostname,
      "paths" : "/admin,/assets"
  })
  trust = true

  constraints = var.constraints
}

# Create Juju secret for SMTP credentials
resource "juju_secret" "smtp_credentials" {
  model_uuid = data.juju_model.sso.uuid
  name       = "smtp-credentials"
  value = {
    user     = var.smtp_username
    password = var.smtp_password
  }
}

# Grant access to the SMTP credentials secret to the Ubuntu SSO application
resource "juju_access_secret" "smtp_credentials_access" {
  model_uuid = data.juju_model.sso.uuid
  secret_id  = juju_secret.smtp_credentials.secret_id
  applications = [
    module.ubuntu_sso.app_name
  ]
}

# Deploy the Ubuntu SSO charm in the sso model using the local module
module "ubuntu_sso" {
  source = "../../terraform"

  model    = data.juju_model.sso.uuid
  app_name = "ubuntu-sso"
  channel  = var.ubuntu_sso.channel
  base     = var.ubuntu_sso.base
  units    = var.ubuntu_sso.units
  config = merge(var.ubuntu_sso.config, {
    smtp_host           = var.smtp_host
    smtp_port           = tostring(var.smtp_port)
    smtp_tls            = tostring(var.smtp_tls)
    smtp_relay_hostport = var.smtp_relay_hostport
    smtp_auth           = juju_secret.smtp_credentials.secret_uri
  })

  constraints = var.constraints

  registry_credentials = var.registry_credentials
}
