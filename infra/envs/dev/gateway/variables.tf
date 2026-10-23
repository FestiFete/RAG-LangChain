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

variable "tester_permission_set" {
  description = "Jeu de permissions IAM Identity Center autorisé à endosser le rôle testeur de la Gateway. null : pas de testeur."
  type        = string
  default     = null
}

variable "policy_engine_mode" {
  description = "Mode du moteur de politiques Cedar : ENFORCE, ou LOG_ONLY le temps d'un essai (-var policy_engine_mode=LOG_ONLY)."
  type        = string
  default     = "ENFORCE"
}
