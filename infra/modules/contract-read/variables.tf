variable "project" {
  description = "Nom court du projet (premier segment du chemin)."
  type        = string
}

variable "scope" {
  description = "Portée du contrat lu : un environnement (dev, prod), shared ou account."
  type        = string

  validation {
    condition     = contains(["dev", "prod", "shared", "account"], var.scope)
    error_message = "dev, prod, shared ou account."
  }
}

variable "component" {
  description = "Composant lu (api, vector-store, edge…) ; null : directement sous la portée."
  type        = string
  default     = null
}

variable "keys" {
  description = "Clés à lire."
  type        = list(string)
}
