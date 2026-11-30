variable "project" {
  description = "Nom du projet, préfixe des ressources."
  type        = string
  default     = "rag"
}

variable "region" {
  description = "Région AWS principale."
  type        = string
  default     = "eu-west-3"
}

variable "environments" {
  description = "Environnements dont les rôles qui appellent Bedrock sont protégés par le coupe-circuit (contrats /<projet>/<env>/<composant>/role-name, voir bedrock_components)."
  type        = list(string)
  default     = ["dev", "prod"]

  validation {
    condition     = length(var.environments) > 0 && alltrue([for e in var.environments : contains(["dev", "prod"], e)])
    error_message = "Au moins un environnement, parmi dev et prod."
  }
}

variable "monthly_budget_usd" {
  description = "Budget mensuel du compte, en dollars ; à 100 %, Bedrock est coupé pour les rôles protégés de chaque environnement (ADR-0054)."
  type        = number
  default     = 20
}

variable "bedrock_components" {
  description = "Couches dont le rôle appelle Bedrock : agent (AgentCore Runtime), tools (embeddings de la recherche). L'ancienne Lambda (api) est retirée (ADR-0089)."
  type        = list(string)
  default     = ["agent", "tools"]
}

variable "trace_indexing_percent" {
  description = "Part des traces indexées pour la recherche (X-Ray trace summaries) ; 1 % est gratuit."
  type        = number
  default     = 1

  validation {
    condition     = var.trace_indexing_percent >= 0 && var.trace_indexing_percent <= 100
    error_message = "Entre 0 et 100."
  }
}

variable "trail_retention_days" {
  description = "Conservation des fichiers de la piste CloudTrail, en jours (P8.10, ADR-0087)."
  type        = number
  default     = 90
}
