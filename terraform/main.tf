/**
 * # Terraform Module for Ubuntu SSO K8s Operator
 *
 * This is a Terraform module facilitating the deployment of the ubuntu-sso-k8s-operator
 * charm using the Juju Terraform provider.
 */

resource "juju_application" "application" {
  name        = var.app_name
  model_uuid  = var.model
  trust       = true
  config      = var.config
  constraints = var.constraints
  units       = var.units

  registry_credentials = var.registry_credentials

  charm {
    name     = "ubuntu-sso"
    base     = var.base
    channel  = var.channel
    revision = var.revision
  }
}
