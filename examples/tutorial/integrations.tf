# --- Offers in the dependencies model ---

# Offer the PostgreSQL database endpoint
resource "juju_offer" "postgresql" {
  name             = "postgresql"
  application_name = module.postgresql.application_name
  endpoints        = ["database"]
  model_uuid       = juju_model.core.uuid
}

# Offer the Valkey cache endpoint
resource "juju_offer" "valkey" {
  name             = "valkey"
  application_name = juju_application.valkey.name
  endpoints        = ["valkey-client"]
  model_uuid       = juju_model.core.uuid
}

# Offer the ingress-configurator endpoint (ingress interface)
resource "juju_offer" "ingress_configurator" {
  name             = "ingress-configurator"
  application_name = module.ingress_configurator.app_name
  endpoints        = ["ingress"]
  model_uuid       = juju_model.core.uuid
}


# --- Integrations in the sso model ---

# Integrate SSO database requires endpoint with PostgreSQL offer
resource "juju_integration" "sso_database" {
  model_uuid = juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "database"
  }

  application {
    offer_url = juju_offer.postgresql.url
  }
}

# Integrate SSO cache requires endpoint with Valkey offer
resource "juju_integration" "sso_cache" {
  model_uuid = juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "cache"
  }

  application {
    offer_url = juju_offer.valkey.url
  }
}

# Integrate SSO public-ingress requires endpoint with Ingress Configurator offer
resource "juju_integration" "sso_public_ingress" {
  model_uuid = juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "public-ingress"
  }

  application {
    offer_url = juju_offer.ingress_configurator.url
  }
}
