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
  description = "Étiquette de l'image du Runtime (SHA du commit, scripts/push-image.sh runtime). Résolue en empreinte."
  type        = string
}

variable "endpoint_version" {
  description = "Version servie par l'endpoint « live » ; null : la dernière. Retour arrière : -var endpoint_version=3."
  type        = string
  default     = null
}

variable "trace_content" {
  description = "Garder le contenu des conversations dans les traces ; false : masqué avant l'envoi (ADR-0085)."
  type        = bool
  default     = false
}
