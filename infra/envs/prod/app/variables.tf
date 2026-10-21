variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062)."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "dev ou prod."
  }
}

variable "region" {
  description = "Région AWS (ADR-0030)."
  type        = string
  default     = "eu-west-3"
}

variable "image_tag" {
  description = "Étiquette de l'image à déployer (SHA du commit, ADR-0045). Résolue en empreinte avant le déploiement."
  type        = string
}

variable "reserved_concurrency" {
  description = "Exécutions réservées (1 en dev, ADR-0026)."
  type        = number
  default     = null
}
