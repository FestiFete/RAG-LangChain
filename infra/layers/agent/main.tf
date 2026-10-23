# Module de couche « agent » (P8.5c, ADR-0080) : l'agent LangGraph sur AgentCore Runtime, configuré à partir des
# CONTRATS des couches « shared » (dépôt, limite) et « gateway » (outils), et son propre contrat pour le BFF (P8.6).
# Appelé par infra/envs/<env>/agent, qui ne fournit que des valeurs.

data "aws_caller_identity" "current" {}

locals {
  prefix     = "${var.project}-${var.environment}"
  account_id = data.aws_caller_identity.current.account_id
}

# --- Contrats lus (jamais l'état Terraform d'une autre couche) ---------------------------------------
module "registry" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "agent-registry"
  keys      = ["repository-name", "repository-url", "repository-arn"]
}

module "gateway" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "gateway"
  keys      = ["gateway-url", "gateway-arn"]
}

module "ci" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "ci"
  keys      = ["workload-boundary-arn"]
}

# L'étiquette est résolue en EMPREINTE : une étiquette absente fait échouer le plan, et chaque version du Runtime
# référence des octets précis (le plan montre tout changement d'image).
data "aws_ecr_image" "agent" {
  repository_name = module.registry.values["repository-name"]
  image_tag       = var.image_tag
}

locals {
  inference_profile_arns = ["arn:aws:bedrock:${var.region}:${local.account_id}:inference-profile/${var.llm_model}"]
  # Région « eu-* » : l'IAM elle-même interdit qu'un appel soit servi hors d'Europe (ADR-0030).
  foundation_model_arns = ["arn:aws:bedrock:eu-*::foundation-model/${trimprefix(var.llm_model, "eu.")}"]
}

# --- Mémoire courte de la conversation (P8.7, ADR-0084) ------------------------------------------------------
# Des ÉVÉNEMENTS (question, réponse) par session, sans stratégie d'extraction : pas de mémoire longue. AWS les garde
# 7 jours au moins (minimum du service) ; l'agent ne relit que la dernière heure ; « Nouvelle conversation » les
# efface tout de suite. Chiffrement par une clé AWS.
resource "aws_bedrockagentcore_memory" "conversation" {
  name                  = "${var.project}_${var.environment}_memory"
  description           = "Conversations de la page publique (${var.environment}) : 7 jours au plus, effaçables"
  event_expiry_duration = 7
}

module "runtime" {
  source = "../../modules/agent-runtime"

  name        = "${var.project}_${var.environment}_agent"
  description = "Agent constitutionnel (${var.environment}) : LangGraph, outils par la Gateway"
  # Le nom que la Gateway accepte d'avance (layers/gateway : runtime_role_name, ADR-0075 ; Cedar, ADR-0076).
  role_name = "${local.prefix}-runtime"

  image_uri      = "${module.registry.values["repository-url"]}@${data.aws_ecr_image.agent.image_digest}"
  repository_arn = module.registry.values["repository-arn"]
  gateway_arn    = module.gateway.values["gateway-arn"]

  bedrock_inference_profile_arns = local.inference_profile_arns
  bedrock_foundation_model_arns  = local.foundation_model_arns
  permissions_boundary_arn       = module.ci.values["workload-boundary-arn"]
  endpoint_version               = var.endpoint_version
  memory_arn                     = aws_bedrockagentcore_memory.conversation.arn
  # Entrée (P8.6b, ADR-0082) : le BFF seulement, dont le nom est réservé ici (layers/bff : « <prefix>-bff »).
  allowed_invoker_arns = ["arn:aws:iam::${local.account_id}:role/${local.prefix}-bff"]

  # Configuration 12-factor du paquet (rag_app.config, préfixe RAG_). Pas de base vectorielle ni d'embedding :
  # les outils sont dans la Gateway (ADR-0078). Pas de LangFuse : hors de la prod AgentCore (ADR-0070).
  environment_variables = {
    RAG_MODEL_PROVIDER     = "bedrock"
    RAG_LLM_MODEL          = var.llm_model
    RAG_AWS_REGION         = var.region
    RAG_TOOLS_SOURCE       = "gateway"
    RAG_GATEWAY_URL        = module.gateway.values["gateway-url"]
    RAG_MAX_OUTPUT_TOKENS  = "800"
    RAG_MAX_QUESTION_CHARS = "500"
    RAG_MAX_GRAPH_STEPS    = "10"
    RAG_LANGFUSE_ENABLED   = "false"
    RAG_MEMORY_ID          = aws_bedrockagentcore_memory.conversation.id
  }
}

# --- Contrat publié pour le BFF (P8.6) et les scripts ----------------------------------------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "agent"
  description = "Contrat de la couche agent (${var.environment})"
  values = {
    "runtime-id"    = module.runtime.runtime_id
    "runtime-arn"   = module.runtime.runtime_arn
    "endpoint-name" = module.runtime.endpoint_name
    "endpoint-arn"  = module.runtime.endpoint_arn
    "role-name"     = module.runtime.role_name
    "memory-id"     = aws_bedrockagentcore_memory.conversation.id
  }
}
