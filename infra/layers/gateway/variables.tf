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

variable "tester_permission_set" {
  description = "Jeu de permissions IAM Identity Center dont les sessions peuvent endosser le rôle testeur (ex. AdministratorAccess). null : pas de rôle testeur (prod)."
  type        = string
  default     = null
}

variable "policy_engine_mode" {
  description = "Mode du moteur de politiques Cedar : ENFORCE, ou LOG_ONLY pour essayer une politique sans l'imposer."
  type        = string
  default     = "ENFORCE"
}
