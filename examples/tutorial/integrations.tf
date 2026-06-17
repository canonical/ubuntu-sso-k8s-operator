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

# Offer the Traefik public-route endpoint (traefik-route interface)
resource "juju_offer" "traefik_route" {
  name             = "traefik-route"
  application_name = module.ingress.app_name
  endpoints        = ["traefik-route"]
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

# Integrate SSO public-route requires endpoint with Traefik route offer
resource "juju_integration" "sso_public_route" {
  model_uuid = juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "public-route"
  }

  application {
    offer_url = juju_offer.traefik_route.url
  }
}
