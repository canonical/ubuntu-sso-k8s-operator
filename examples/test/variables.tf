variable "model_uuid" {
  type = string
}

variable "ubuntu_sso" {
  description = "The configurations of the Ubuntu SSO application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/edge")
    base    = optional(string, "ubuntu@24.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "valkey" {
  description = "The configurations of the Valkey application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "9/edge")
    base    = optional(string, "ubuntu@26.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "ingress_configurator" {
  description = "The configurations of the ingress configurator application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/edge")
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

variable "logging_offer_url" {
  description = "Juju offer URL for the Loki logging endpoint."
  type        = string
  default     = null
}

variable "constraints" {
  description = "Application constraints"
  type        = string
  default     = ""
}

variable "external_hostname" {
  description = "External hostname for the ingress route"
  type        = string
}

variable "internal_hostname" {
  description = "External hostname for the internal ingress route"
  type        = string
}

variable "registry_credentials" {
  description = "OCI image registry credentials for OCI images specified in the charm resources"
  type = map(object({
    username = string
    password = string
  }))
  default   = {}
  sensitive = true
}

variable "smtp_username" {
  description = "SMTP auth username"
  type        = string
  default     = ""
}

variable "smtp_password" {
  description = "SMTP auth password"
  type        = string
  default     = ""
  sensitive   = true
}

variable "smtp_host" {
  description = "The SMTP server host"
  type        = string
  default     = "localhost"
}

variable "smtp_port" {
  description = "The SMTP server port"
  type        = number
  default     = 25
}

variable "smtp_tls" {
  description = "Whether to use TLS for the SMTP connection"
  type        = bool
  default     = false
}

variable "smtp_relay_hostport" {
  description = "The configuration for the Postfix relay in host:port format"
  type        = string
  default     = "localhost:25"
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
