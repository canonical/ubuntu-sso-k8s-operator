variable "ubuntu_sso" {
  description = "The configurations of the Ubuntu SSO application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/stable")
    base    = optional(string, "ubuntu@20.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "postgresql" {
  description = "The configurations of the PostgreSQL application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "14/stable")
    base    = optional(string, "ubuntu@22.04")
    config  = optional(map(string), {})
  })
  default = {}
}

variable "redis" {
  description = "The configurations of the Redis application."
  type = object({
    units   = optional(number, 1)
    channel = optional(string, "latest/stable")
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

variable "constraints" {
  description = "Application constraints"
  type        = string
  default     = ""
}

variable "external_hostname" {
  description = "External hostname for the ingress route"
  type        = string
  default     = "sso.example.com"
}

variable "routing_mode" {
  description = "Traefik routing mode"
  type        = string
  default     = "path"
}

variable "lego_config" {
  description = "Configuration options for LEGO certificates operator"
  type = object({
    email                       = string
    httpreq_endpoint            = string
    httpreq_http_timeout        = optional(number, 30)
    httpreq_propagation_timeout = optional(number, 120)
  })
  default = {
    email            = "admin@example.com"
    httpreq_endpoint = "http://httpreq.example.com"
  }
}

variable "httpreq_username" {
  description = "Username for LEGO httpreq plugin"
  type        = string
  default     = "admin"
}

variable "httpreq_password" {
  description = "Password for LEGO httpreq plugin"
  type        = string
  sensitive   = true
  default     = "password"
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

