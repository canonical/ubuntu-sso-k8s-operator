# --- Offers in the dependencies model ---

# Offer the PostgreSQL database endpoint
resource "juju_offer" "postgresql" {
  name             = "postgresql"
  application_name = module.postgresql.application_name
  endpoints        = ["database"]
  model_uuid       = juju_model.core.uuid
}

# Offer the Redis cache endpoint
resource "juju_offer" "redis" {
  name             = "redis"
  application_name = juju_application.redis.name
  endpoints        = ["redis"]
  model_uuid       = juju_model.core.uuid
}

# Offer the ingress-configurator endpoint (ingress interface)
resource "juju_offer" "ingress_configurator" {
  name             = "ingress-configurator"
  application_name = module.ingress_configurator.app_name
  endpoints        = ["ingress"]
  model_uuid       = juju_model.core.uuid
}


resource "juju_integration" "ingress_lego" {
  depends_on = [module.ingress, module.lego]

  model_uuid = juju_model.core.uuid

  application {
    name     = module.ingress.app_name
    endpoint = "certificates"
  }

  application {
    name     = module.lego.app_name
    endpoint = "certificates"
  }
}

resource "juju_integration" "ingress_configurator_traefik" {
  depends_on = [module.ingress, module.ingress_configurator]

  model_uuid = juju_model.core.uuid

  application {
    name     = module.ingress_configurator.app_name
    endpoint = "ingress"
  }

  application {
    name     = module.ingress.app_name
    endpoint = "upstream-ingress"
  }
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

# Integrate SSO cache requires endpoint with Redis offer
resource "juju_integration" "sso_cache" {
  model_uuid = juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "cache"
  }

  application {
    offer_url = juju_offer.redis.url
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
