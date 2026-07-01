# --- Offers in the dependencies model ---

# PostgreSQL database offer
data "juju_offer" "database" {
  url = var.database_offer_url
}

# HAProxy route offers
data "juju_offer" "haproxy_route_public" {
  url = var.haproxy_route_public_offer_url
}

data "juju_offer" "haproxy_route_internal" {
  url = var.haproxy_route_internal_offer_url
}

# Integrate Ingress Configurator with HAProxy route and Traefik (public)
resource "juju_integration" "ingress_configurator_public_haproxy" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ingress_configurator_public.app_name
    endpoint = "haproxy-route"
  }

  application {
    offer_url = data.juju_offer.haproxy_route_public.url
  }
}

resource "juju_integration" "ingress_configurator_public_traefik" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ingress_configurator_public.app_name
    endpoint = "ingress"
  }

  application {
    name     = module.ingress.app_name
    endpoint = "upstream-ingress"
  }
}

# Integrate Ingress Configurator with HAProxy route and Traefik (internal)
resource "juju_integration" "ingress_configurator_internal_haproxy" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ingress_configurator_internal.app_name
    endpoint = "haproxy-route"
  }

  application {
    offer_url = data.juju_offer.haproxy_route_internal.url
  }
}

resource "juju_integration" "ingress_configurator_internal_traefik" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ingress_configurator_internal.app_name
    endpoint = "ingress"
  }

  application {
    name     = module.internal_ingress.app_name
    endpoint = "upstream-ingress"
  }
}

# --- Integrations in the sso model ---

# Integrate SSO database requires endpoint with PostgreSQL offer
resource "juju_integration" "sso_database" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "database"
  }

  application {
    offer_url = data.juju_offer.database.url
  }
}

# Integrate SSO cache requires endpoint with Redis offer
resource "juju_integration" "sso_cache" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "cache"
  }

  application {
    name = juju_application.redis.name
    endpoint = "redis"
  }
}

# Integrate SSO public-ingress and internal-ingress
resource "juju_integration" "sso_public_ingress" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "public-ingress"
  }

  application {
    name     = module.ingress_configurator_public.app_name
    endpoint = "ingress"
  }
}

resource "juju_integration" "sso_internal_ingress" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "internal-ingress"
  }

  application {
    name     = module.ingress_configurator_internal.app_name
    endpoint = "ingress"
  }
}