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
  description = "Environnements dont la Lambda est protégée par le coupe-circuit (leur contrat /<projet>/<env>/api/role-name doit exister)."
  type        = list(string)
  default     = ["dev", "prod"]

  validation {
    condition     = length(var.environments) > 0 && alltrue([for e in var.environments : contains(["dev", "prod"], e)])
    error_message = "Au moins un environnement, parmi dev et prod."
  }
}

variable "monthly_budget_usd" {
  description = "Budget mensuel du compte, en dollars ; à 100 %, Bedrock est coupé pour la Lambda de chaque environnement (ADR-0054)."
  type        = number
  default     = 20
}
