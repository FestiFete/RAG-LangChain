variable "project" {
  description = "Nom court du projet (préfixe des noms et des chemins SSM)."
  type        = string
  default     = "rag"
}

variable "region" {
  description = "Région AWS (ADR-0030)."
  type        = string
  default     = "eu-west-3"
}

variable "max_image_count" {
  description = "Nombre d'images conservées dans le dépôt."
  type        = number
  default     = 10
}

variable "github_repository" {
  description = "Dépôt GitHub autorisé à utiliser les rôles de la CI (ADR-0056)."
  type        = string
  default     = "FestiFete/RAG-LangChain"
}

variable "github_repository_ids" {
  description = "Identifiants numériques de FestiFete et de RAG-LangChain (sujet OIDC immuable, ADR-0057)."
  type = object({
    owner      = number
    repository = number
  })
  default = {
    owner      = 1170742
    repository = 1425609029
  }
}

variable "environments" {
  description = "Environnements dont la CI gère les rôles, et dont le Runtime et les outils peuvent appeler Bedrock (mêmes environnements que la couche account)."
  type        = list(string)
  default     = ["dev", "prod"]

  validation {
    condition     = length(var.environments) > 0 && alltrue([for e in var.environments : contains(["dev", "prod"], e)])
    error_message = "Au moins un environnement, parmi dev et prod."
  }
}
