variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM)."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "dev ou prod."
  }
}

variable "reserved_concurrency" {
  description = "Exécutions réservées et plafonnées du BFF (questions traitées en même temps) ; null : pas de réservation."
  type        = number
  default     = null
}
