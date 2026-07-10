# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

variable "model" {
  description = "The Juju model uuid"
  type        = string
}

variable "app_name" {
  description = "The Juju application name"
  type        = string
}

variable "config" {
  description = "The charm config"
  type        = map(string)
  default     = {}
}

variable "constraints" {
  description = "The constraints to be applied"
  type        = string
  default     = ""
}

variable "units" {
  description = "The number of units"
  type        = number
  default     = 1
}

variable "base" {
  description = "The charm base"
  type        = string
  default     = "ubuntu@24.04"
}

variable "channel" {
  description = "The charm channel"
  type        = string
  default     = "latest/stable"
}

variable "revision" {
  description = "The charm revision"
  type        = number
  nullable    = true
  default     = null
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
