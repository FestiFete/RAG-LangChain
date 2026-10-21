variable "project" {
  description = "Nom court du projet (premier segment du chemin)."
  type        = string
}

variable "scope" {
  description = "Portée : un environnement (dev, prod), shared ou account."
  type        = string

  validation {
    condition     = contains(["dev", "prod", "shared", "account"], var.scope)
    error_message = "dev, prod, shared ou account."
  }
}

variable "component" {
  description = "Composant publié (api, vector-store, edge…) ; null : directement sous la portée."
  type        = string
  default     = null
}

variable "description" {
  description = "Début de la description de chaque paramètre (suivi de « : <clé> »)."
  type        = string
}

variable "values" {
  description = "Clés et valeurs publiées (non secrètes)."
  type        = map(string)
}
