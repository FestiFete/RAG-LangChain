variable "name" {
  description = "Préfixe des noms (sujet SNS, alarmes, tableau de bord, espace de métriques), ex. rag-dev."
  type        = string
}

variable "alert_email" {
  description = "Adresse qui reçoit les alertes (l'abonnement doit être confirmé par le lien reçu)."
  type        = string
  sensitive   = true
}

variable "function_name" {
  description = "Fonction Lambda surveillée."
  type        = string
}

variable "log_group_name" {
  description = "Groupe de journaux JSON de la fonction (source des métriques métier)."
  type        = string
}

variable "agent_log_group_name" {
  description = "Groupe de journaux JSON de l'agent s'il est séparé de la fonction (AgentCore Runtime, P8.8) : source des refus et des tokens. null : ceux de la fonction."
  type        = string
  default     = null
}

variable "function_timeout_seconds" {
  description = "Timeout de la fonction : l'alarme de latence se déclenche avant de l'atteindre."
  type        = number
  default     = 30
}

variable "distribution_id" {
  description = "Distribution CloudFront (tableau de bord)."
  type        = string
}

variable "web_acl_name" {
  description = "Web ACL WAF (tableau de bord)."
  type        = string
}

variable "region" {
  description = "Région de la fonction (les métriques CloudFront et WAF sont en us-east-1)."
  type        = string
}

variable "daily_cost_threshold_usd" {
  description = "Seuil de l'alarme de coût Bedrock estimé, en dollars par jour."
  type        = number
  default     = 1
}

variable "price_input_per_million_usd" {
  description = "Prix Bedrock du modèle de génération, par million de tokens d'entrée (Haiku 4.5, eu-west-3 : 1,10 $)."
  type        = number
  default     = 1.10
}

variable "price_output_per_million_usd" {
  description = "Prix par million de tokens de sortie (Haiku 4.5, eu-west-3 : 5,50 $)."
  type        = number
  default     = 5.50
}

variable "hourly_invocations_threshold" {
  description = "Invocations par heure au-delà desquelles le trafic est jugé anormal."
  type        = number
  default     = 300
}

variable "agentcore" {
  description = "Ressources AgentCore surveillées (C1c, ADR-0095). null : aucune alarme AgentCore (environnement sans agent)."
  type = object({
    runtime_arn         = string
    runtime_metric_name = string # dimension « Name » des métriques du Runtime : <nom du runtime>::<endpoint>
    gateway_arn         = string
    memory_arn          = string
    policy_engine_id    = string
  })
  default = null
}

variable "sessions_per_hour_threshold" {
  description = "Sessions du Runtime par heure au-delà desquelles la dépense dérive (une microVM par session)."
  type        = number
  default     = 100
}

variable "prompt_attacks_per_hour_threshold" {
  description = "Questions détectées comme attaques de prompt en 1 h au-delà desquelles on alerte (au-dessus d'un passage du jeu adversarial)."
  type        = number
  default     = 20
}
