variable "github_repository" {
  description = "Dépôt GitHub autorisé, « propriétaire/nom » (les jetons des autres dépôts sont refusés)."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "Format « propriétaire/nom »."
  }
}

variable "name_prefix" {
  description = "Préfixe des rôles de la CI. Différent du préfixe des ressources (rag-) : le rôle déployeur ne peut pas modifier ses propres droits."
  type        = string
  default     = "github-rag-ci"
}

variable "managed_resource_prefix" {
  description = "Préfixe des rôles et politiques IAM que le rôle déployeur peut gérer (ceux du projet)."
  type        = string
  default     = "rag-"
}

variable "deploy_environments" {
  description = "Environnements GitHub (protégés) autorisés à endosser le rôle déployeur."
  type        = list(string)
  default     = ["dev"]
}

variable "protected_parameter_paths" {
  description = "Chemins SSM (secrets) que le rôle de plan ne doit jamais lire, ex. /rag/*/langfuse/*."
  type        = list(string)
  default     = []
}

variable "max_session_seconds" {
  description = "Durée maximale d'une session de la CI."
  type        = number
  default     = 3600
}
