variable "github_repository" {
  description = "Dépôt GitHub autorisé, « propriétaire/nom » (les jetons des autres dépôts sont refusés)."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "Format « propriétaire/nom »."
  }
}

variable "github_repository_ids" {
  description = "Identifiants numériques du propriétaire et du dépôt (gh api repos/<propriétaire>/<nom> --jq '.owner.id, .id'), présents dans le sujet immuable du jeton."
  type = object({
    owner      = number
    repository = number
  })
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

variable "workload_boundary_policy_json" {
  description = "Limite de permissions (document JSON) imposée à tout rôle du projet créé ou modifié par la CI : le plafond de ce que ces rôles pourront jamais faire."
  type        = string
}

variable "protected_policy_arn_patterns" {
  description = "Politiques que la CI ne doit jamais détacher ni réécrire (coupe-circuit budgétaire), motifs d'ARN."
  type        = list(string)
  default     = []
}

variable "pass_role_services" {
  description = "Services auxquels la CI peut confier un rôle du projet (iam:PassedToService)."
  type        = list(string)
  default     = ["lambda.amazonaws.com"]
}

variable "managed_role_name_patterns" {
  description = "Motifs des noms de rôles que la CI peut créer et modifier (null : <managed_resource_prefix>*). À restreindre aux rôles couverts par le coupe-circuit."
  type        = list(string)
  default     = null
}

variable "content_log_group_patterns" {
  description = "Groupes de journaux qui contiennent des conversations (traces, journaux de l'agent) : le rôle de plan ne peut pas les lire. Liste vide : pas de refus."
  type        = list(string)
  default     = []
}

variable "content_bucket_patterns" {
  description = "Buckets dont les objets peuvent contenir des conversations (piste CloudTrail) : le rôle de plan ne peut pas les lire."
  type        = list(string)
  default     = []
}
