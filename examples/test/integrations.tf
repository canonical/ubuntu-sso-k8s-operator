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

# Loki logging offer
data "juju_offer" "logging" {
  count = var.logging_offer_url != null && var.logging_offer_url != "" ? 1 : 0
  url   = var.logging_offer_url
}

# Integrate Ingress Configurator with HAProxy route (public)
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

# Integrate Ingress Configurator with HAProxy route (internal)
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

# Integrate SSO cache requires endpoint with Valkey application
resource "juju_integration" "sso_cache" {
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "cache"
  }

  application {
    name     = juju_application.valkey.name
    endpoint = "valkey-client"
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

# Integrate SSO logging requires endpoint with Loki logging offer
resource "juju_integration" "sso_logging" {
  count      = var.logging_offer_url != null && var.logging_offer_url != "" ? 1 : 0
  model_uuid = data.juju_model.sso.uuid

  application {
    name     = module.ubuntu_sso.app_name
    endpoint = "logging"
  }

  application {
    offer_url = data.juju_offer.logging[0].url
  }
}