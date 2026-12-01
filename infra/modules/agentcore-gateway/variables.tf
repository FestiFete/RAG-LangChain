variable "name" {
  description = "Nom de la Gateway (aussi nom de son rôle IAM)."
  type        = string

  validation {
    condition     = can(regex("^([0-9a-zA-Z][-]?){1,100}$", var.name))
    error_message = "Lettres, chiffres et tirets isolés (format imposé par AgentCore)."
  }
}

variable "description" {
  description = "Description de la Gateway."
  type        = string
  default     = null
}

variable "instructions" {
  description = "Instructions MCP renvoyées au client à l'initialisation : à quoi servent ces outils."
  type        = string
  default     = null
}

variable "target_name" {
  description = "Nom de la cible : préfixe des outils vus par le LLM (« <cible>___<outil> »)."
  type        = string

  validation {
    condition     = can(regex("^([0-9a-zA-Z][-]?){1,100}$", var.target_name))
    error_message = "Lettres, chiffres et tirets isolés (format imposé par AgentCore)."
  }
}

variable "tools_function_name" {
  description = "Nom de la Lambda d'outils (description de la cible)."
  type        = string
}

variable "tools_function_arn" {
  description = "ARN de la Lambda d'outils : la seule fonction que le rôle de la Gateway peut invoquer."
  type        = string
}

variable "tool_schemas" {
  description = "Outils exposés (format MCP : name, description, inputSchema avec des propriétés de type chaîne)."
  type = list(object({
    name        = string
    description = string
    inputSchema = object({
      type       = string
      properties = map(object({ type = string, description = string }))
      required   = list(string)
    })
  }))
}

variable "permissions_boundary_arn" {
  description = "Limite de permissions du rôle de la Gateway (ADR-0060)."
  type        = string
}

variable "allowed_invoker_arns" {
  description = "ARN des SEULS rôles autorisés à appeler la Gateway (aws:PrincipalArn) ; ils peuvent ne pas exister encore. Tous les autres sont refusés, administrateur compris."
  type        = list(string)

  validation {
    condition     = length(var.allowed_invoker_arns) > 0 && alltrue([for a in var.allowed_invoker_arns : can(regex("^arn:aws:iam::[0-9]{12}:role/", a))])
    error_message = "Au moins un ARN de rôle IAM (arn:aws:iam::<compte>:role/…) : sans liste, personne ne pourrait appeler."
  }
}

variable "policy_engine_mode" {
  description = "Mode du moteur de politiques : ENFORCE (les refus s'appliquent) ou LOG_ONLY (tout passe, décisions mesurées)."
  type        = string
  default     = "ENFORCE"

  validation {
    condition     = contains(["ENFORCE", "LOG_ONLY"], var.policy_engine_mode)
    error_message = "ENFORCE ou LOG_ONLY."
  }
}
