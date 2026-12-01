# Module de couche « tools » (P8.1, ADR-0072) : la Lambda des outils de l'agent (module rag-tools), configurée à
# partir des CONTRATS des couches « data » et « shared » (ADR-0027), et son propre contrat pour la Gateway (P8.2).
# Appelé par infra/envs/<env>/tools, qui ne fournit que des valeurs.

data "aws_caller_identity" "current" {}

locals {
  prefix     = "${var.project}-${var.environment}"
  account_id = data.aws_caller_identity.current.account_id
}

# --- Contrats lus (jamais l'état Terraform d'une autre couche) ---------------------------------------
module "vector_store" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "vector-store"
  keys      = ["bucket-name", "index-name", "index-arn", "embedding-model"]
}

module "ci" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "ci"
  keys      = ["workload-boundary-arn"]
}

locals {
  vector_store       = module.vector_store.values
  embedding_model    = local.vector_store["embedding-model"] # le MÊME modèle qu'à l'ingestion, lu dans le contrat
  system_profile_arn = "arn:aws:bedrock:${var.region}:${local.account_id}:inference-profile/${local.embedding_model}"
}

# Profil d'inférence d'APPLICATION (C1b, ADR-0094) : le coût des embeddings de la recherche porte les étiquettes de
# la couche. L'ingestion (hors ligne, rare) garde le profil système.
resource "aws_bedrock_inference_profile" "embedding" {
  name = "${local.prefix}-embedding"
  # Bedrock n'accepte ici que des lettres et chiffres ASCII, « : » et « . », séparés par un seul espace, « _ » ou « - »
  description = "Search embeddings ${var.environment} cost allocation"

  model_source {
    copy_from = local.system_profile_arn
  }
}

module "tools" {
  source = "../../modules/rag-tools"

  function_name        = "${local.prefix}-tools"
  source_dir           = "${path.module}/../../../src/rag_tools"
  reserved_concurrency = var.reserved_concurrency

  permissions_boundary_arn         = module.ci.values["workload-boundary-arn"]
  vector_index_arn                 = local.vector_store["index-arn"]
  embedding_inference_profile_arns = [aws_bedrock_inference_profile.embedding.arn, local.system_profile_arn]
  # Région « eu-* » : l'IAM interdit qu'un appel soit servi hors d'Europe (ADR-0030).
  embedding_foundation_model_arn = "arn:aws:bedrock:eu-*::foundation-model/${trimprefix(local.embedding_model, "eu.")}"

  environment_variables = {
    RAG_S3_VECTOR_BUCKET = local.vector_store["bucket-name"]
    RAG_S3_VECTOR_INDEX  = local.vector_store["index-name"]
    RAG_EMBEDDING_MODEL  = aws_bedrock_inference_profile.embedding.arn # même modèle, étiqueté (ADR-0094)
    RAG_RETRIEVAL_K      = "4"
  }
}

# --- Contrat publié pour la Gateway (P8.2) --------------------------------------------------------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "tools"
  description = "Contrat de la couche tools (${var.environment})"
  values = {
    "function-name" = module.tools.function_name
    "function-arn"  = module.tools.function_arn
    "role-name"     = module.tools.role_name
    "log-group"     = module.tools.log_group_name
  }
}
