variable "model_uuid" {
  type = string
}

variable "ubuntu_sso" {
  description = "The configurations of the Ubuntu SSO application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/edge")
    base    = optional(string, "ubuntu@22.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "redis" {
  description = "The configurations of the Redis application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/edge")
    base    = optional(string, "ubuntu@22.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "traefik" {
  description = "The configurations of the Traefik application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/stable")
    base    = optional(string, "ubuntu@20.04")
    config  = optional(map(string), {})
  })
  default = {
    channel = "latest/stable"
  }
}

variable "ingress_configurator" {
  description = "The configurations of the ingress configurator application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/stable")
    base    = optional(string, "ubuntu@24.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "database_offer_url" {
  description = "Juju offer URL for the PostgreSQL database endpoint."
  type        = string
}

variable "haproxy_route_internal_offer_url" {
  description = "Juju offer URL for the HAProxy admin route endpoint."
  type        = string
}

variable "haproxy_route_public_offer_url" {
  description = "Juju offer URL for the HAProxy public route endpoint."
  type        = string
}

variable "constraints" {
  description = "Application constraints"
  type        = string
  default     = ""
}

variable "external_hostname" {
  description = "External hostname for the ingress route"
  type        = string
  default     = "sso.iam.test.canonical.com"
}

variable "internal_hostname" {
  description = "External hostname for the internal ingress route"
  type        = string
  default     = "sso-admin.iam.test.canonical.com"
}

variable "routing_mode" {
  description = "Traefik routing mode"
  type        = string
  default     = "path"
}


# Juju specifics
variable "client_id" {
  type      = string
  sensitive = true
}

variable "client_secret" {
  type      = string
  sensitive = true
}

variable "jimm_url" {
  type = string
}
