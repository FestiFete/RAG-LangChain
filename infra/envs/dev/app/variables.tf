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

  validation {
    condition     = can(regex("^[0-9a-f]{12}$", var.image_tag))
    error_message = "SHA de commit sur 12 caractères (scripts/push-image.sh)."
  }
}

variable "llm_model" {
  description = "Profil d'inférence du modèle de génération (ADR-0038)."
  type        = string
  default     = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "reserved_concurrency" {
  description = "Exécutions réservées (1 en dev, ADR-0026) ; null tant que le quota du compte est à 10 (ADR-0043)."
  type        = number
  default     = null
}

variable "memory_size" {
  description = "Mémoire de la Lambda, en Mo."
  type        = number
  default     = 1024
}

variable "langfuse_enabled" {
  description = "Traçage LangFuse sans contenu (ADR-0055) ; les clés doivent exister dans SSM (scripts/put_langfuse_keys.py)."
  type        = bool
  default     = true
}
