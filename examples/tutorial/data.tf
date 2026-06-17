resource "juju_secret" "lego_plugin_secret" {
  model_uuid = juju_model.core.uuid
  name       = "lego-httpreq-plugin-secret"
  value = {
    httpreq-endpoint            = var.lego_config.httpreq_endpoint
    httpreq-http-timeout        = var.lego_config.httpreq_http_timeout
    httpreq-propagation-timeout = var.lego_config.httpreq_propagation_timeout
    httpreq-username            = var.httpreq_username
    httpreq-password            = sensitive(var.httpreq_password)
  }
  info = "Secret for LEGO charm, httpreq config information included"
}

resource "juju_access_secret" "grant" {
  secret_id    = juju_secret.lego_plugin_secret.secret_id
  model_uuid   = juju_model.core.uuid
  applications = [module.lego.app_name]
}
