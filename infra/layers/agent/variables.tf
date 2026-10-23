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

variable "region" {
  description = "Région AWS (ADR-0030)."
  type        = string
}

variable "image_tag" {
  description = "Étiquette de l'image du Runtime (SHA du commit, ADR-0045). Résolue en empreinte avant le déploiement."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{12}$", var.image_tag))
    error_message = "SHA de commit sur 12 caractères (scripts/push-image.sh runtime)."
  }
}

variable "llm_model" {
  description = "Profil d'inférence du modèle de génération (ADR-0038), le même que la Lambda."
  type        = string
  default     = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "endpoint_version" {
  description = "Version servie par l'endpoint « live » ; null : la dernière (retour arrière)."
  type        = string
  default     = null
}

variable "trace_content" {
  description = "Garder le contenu des conversations dans les traces (dev : comprendre, évaluer) ; false : masqué avant l'envoi (prod, ADR-0085)."
  type        = bool
  default     = false
}
