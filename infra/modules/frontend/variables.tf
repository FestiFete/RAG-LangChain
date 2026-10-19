variable "name" {
  description = "Préfixe des noms (politiques CloudFront, OAC), ex. rag-dev-web."
  type        = string
}

variable "bucket_name" {
  description = "Nom du bucket privé qui contient la page (unique au monde)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "3 à 63 caractères : minuscules, chiffres, points et tirets."
  }
}

variable "site_dir" {
  description = "Dossier local des fichiers de la page (index.html, app.js, style.css…), envoyés dans le bucket."
  type        = string
}

variable "api_function_name" {
  description = "Nom de la fonction Lambda derrière /api/* (pour lui accorder l'invocation par CETTE distribution)."
  type        = string
}

variable "api_function_url" {
  description = "Function URL de l'API (https://<id>.lambda-url.<région>.on.aws/), en authentification AWS_IAM."
  type        = string

  validation {
    condition     = can(regex("^https://[a-z0-9]+\\.lambda-url\\.[a-z0-9-]+\\.on\\.aws/?$", var.api_function_url))
    error_message = "Une adresse de Function URL : https://<id>.lambda-url.<région>.on.aws/"
  }
}

variable "api_path_pattern" {
  description = "Chemins routés vers l'API."
  type        = string
  default     = "/api/*"
}

variable "web_acl_arn" {
  description = "ARN du WAF (portée CLOUDFRONT, us-east-1) associé à la distribution ; null = aucun (P4.3)."
  type        = string
  default     = null
}

variable "price_class" {
  description = "Points de présence utilisés (PriceClass_100 : Europe et Amérique du Nord, les moins chers)."
  type        = string
  default     = "PriceClass_100"
}

variable "site_default_ttl" {
  description = "Durée de cache (s) des fichiers de la page : une nouvelle version est visible au plus tard après ce délai."
  type        = number
  default     = 300
}
