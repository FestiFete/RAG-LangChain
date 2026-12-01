# Module « prompt-guardrail » (C2, ADR-0096) : un guardrail Bedrock réduit au filtre d'attaques de prompt (PROMPT_ATTACK),
# appliqué par le BFF à la QUESTION du visiteur (ApplyGuardrail, source INPUT), et sa version publiée.
#
#   detect : le filtre signale (action NONE), la question passe : on mesure détections et faux positifs
#   block  : le filtre bloque (action BLOCK), le BFF répond 400 sans réveiller l'agent
#
# Niveau STANDARD : plus de 60 langues, fuite du prompt système détectée, techniques récentes (many-shot, token
# smuggling) ; exige un profil inter-régions (eu.guardrail.v1:0 : Paris, Francfort, Irlande, Stockholm).
# Niveau CLASSIC : anglais, français et espagnol, sans profil, latence plus faible. Le choix se fait sur mesure.

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  standard = var.tier == "STANDARD"
  # Profil inter-régions, et ses régions de destination : la politique IAM du BFF doit nommer chacune.
  profile_arns = local.standard ? [
    for region in var.profile_destination_regions :
    "arn:aws:bedrock:${region}:${data.aws_caller_identity.current.account_id}:guardrail-profile/${var.profile_id}"
  ] : []
  action = var.mode == "block" ? "BLOCK" : "NONE"
}

resource "aws_bedrock_guardrail" "this" {
  name        = var.name
  description = "Prompt attack filter on visitor questions (${lower(var.tier)}, ${var.mode})" # ASCII : l'API est stricte
  # Message du guardrail lui-même ; le BFF renvoie le sien (rag_bff.handler.BLOCKED_MESSAGE).
  blocked_input_messaging   = "Cette question ne peut pas etre traitee."
  blocked_outputs_messaging = "Cette reponse ne peut pas etre affichee."

  content_policy_config {
    filters_config {
      type            = "PROMPT_ATTACK"
      input_enabled   = true
      input_strength  = var.strength
      input_action    = local.action
      output_enabled  = false # PROMPT_ATTACK ne porte que sur l'entrée : la réponse n'est pas filtrée
      output_strength = "NONE"
    }

    tier_config {
      tier_name = var.tier
    }
  }

  dynamic "cross_region_config" {
    for_each = local.standard ? [1] : []
    content {
      guardrail_profile_identifier = "arn:aws:bedrock:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:guardrail-profile/${var.profile_id}"
    }
  }

  # checkov:skip=CKV_AWS_381:Clé gérée par AWS ; le guardrail ne contient que sa configuration (aucune donnée de visiteur) ; une clé KMS dédiée coûterait ~1 $/mois.
}

# La version que le BFF appelle : figée, contrairement au brouillon (DRAFT). Toute modification du guardrail en
# publie une nouvelle, créée AVANT que l'ancienne soit supprimée : le BFF ne pointe jamais sur une version absente.
resource "aws_bedrock_guardrail_version" "this" {
  guardrail_arn = aws_bedrock_guardrail.this.guardrail_arn
  description   = "Published by Terraform"

  lifecycle {
    create_before_destroy = true
    replace_triggered_by  = [aws_bedrock_guardrail.this]
  }
}
