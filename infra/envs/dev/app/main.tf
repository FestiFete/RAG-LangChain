# Couche « app » de l'environnement : la Lambda de l'agent (module rag-api), configurée à partir des CONTRATS
# publiés par les couches « data » et « shared » (ADR-0027), et son propre contrat pour les couches suivantes.

data "aws_caller_identity" "current" {}

locals {
  prefix     = "${var.project}-${var.environment}"
  account_id = data.aws_caller_identity.current.account_id
}

# --- Contrats lus (jamais l'état Terraform d'une autre couche) ---------------------------------------
data "aws_ssm_parameter" "vector_store" {
  for_each = toset(["bucket-name", "index-name", "index-arn", "embedding-model"])
  name     = "/${var.project}/${var.environment}/vector-store/${each.key}"
}

data "aws_ssm_parameter" "registry" {
  for_each = toset(["repository-name", "repository-url"])
  name     = "/${var.project}/shared/container-registry/${each.key}"
}

# Limite de permissions imposée par la CI à tout rôle du projet (ADR-0060).
data "aws_ssm_parameter" "workload_boundary" {
  name = "/${var.project}/shared/ci/workload-boundary-arn"
}

# Le fournisseur marque toute valeur SSM comme sensible, même de type String. Les contrats sont NON secrets
# par conception (ADR-0027) : on le déclare, pour que le plan affiche les vraies valeurs et reste relisible.
locals {
  vector_store = { for k, p in data.aws_ssm_parameter.vector_store : k => nonsensitive(p.value) }
  registry     = { for k, p in data.aws_ssm_parameter.registry : k => nonsensitive(p.value) }
}

# L'étiquette est résolue en EMPREINTE : une étiquette absente fait échouer le plan, et la fonction
# référence des octets précis (le plan montre tout changement d'image).
data "aws_ecr_image" "api" {
  repository_name = local.registry["repository-name"]
  image_tag       = var.image_tag
}

# Clés LangFuse : SecureString créés HORS de Terraform (scripts/put_langfuse_keys.py). Terraform ne connaît que
# leur NOM et leur ARN : la valeur n'entre jamais dans l'état (ADR-0055).
locals {
  langfuse_parameters = {
    public = "/${var.project}/${var.environment}/langfuse/public-key"
    secret = "/${var.project}/${var.environment}/langfuse/secret-key"
  }
}

locals {
  image_uri       = "${local.registry["repository-url"]}@${data.aws_ecr_image.api.image_digest}"
  embedding_model = local.vector_store["embedding-model"]
  models          = [var.llm_model, local.embedding_model] # profils d'inférence « eu. »

  inference_profile_arns = [for m in local.models : "arn:aws:bedrock:${var.region}:${local.account_id}:inference-profile/${m}"]
  # Région « eu-* » : l'IAM elle-même interdit qu'un appel soit servi hors d'Europe (ADR-0030).
  foundation_model_arns = [for m in local.models : "arn:aws:bedrock:eu-*::foundation-model/${trimprefix(m, "eu.")}"]
}

module "api" {
  source = "../../../modules/rag-api"

  function_name        = "${local.prefix}-api"
  image_uri            = local.image_uri
  memory_size          = var.memory_size
  reserved_concurrency = var.reserved_concurrency

  permissions_boundary_arn = nonsensitive(data.aws_ssm_parameter.workload_boundary.value)

  bedrock_inference_profile_arns = local.inference_profile_arns
  bedrock_foundation_model_arns  = local.foundation_model_arns
  vector_index_arn               = local.vector_store["index-arn"]
  readable_ssm_parameter_arns    = [for p in values(local.langfuse_parameters) : "arn:aws:ssm:${var.region}:${local.account_id}:parameter${p}"]

  # Configuration 12-factor du paquet (rag_app.config, préfixe RAG_). AWS_REGION est fourni par Lambda.
  environment_variables = {
    RAG_MODEL_PROVIDER     = "bedrock"
    RAG_LLM_MODEL          = var.llm_model
    RAG_EMBEDDING_MODEL    = local.embedding_model
    RAG_VECTOR_STORE       = "s3vectors"
    RAG_S3_VECTOR_BUCKET   = local.vector_store["bucket-name"]
    RAG_S3_VECTOR_INDEX    = local.vector_store["index-name"]
    RAG_AWS_REGION         = var.region
    RAG_MAX_OUTPUT_TOKENS  = "800"
    RAG_MAX_QUESTION_CHARS = "500"
    RAG_MAX_GRAPH_STEPS    = "10"
    # Traçage sans contenu (ADR-0055) : les clés sont lues dans SSM au démarrage à froid.
    RAG_LANGFUSE_ENABLED              = tostring(var.langfuse_enabled)
    RAG_LANGFUSE_ENVIRONMENT          = var.environment
    RAG_LANGFUSE_PUBLIC_KEY_PARAMETER = local.langfuse_parameters.public
    RAG_LANGFUSE_SECRET_KEY_PARAMETER = local.langfuse_parameters.secret
  }
}

# --- Contrat publié pour les couches « edge » (P4) et « observability » (P5) ---------------------------
locals {
  contract = {
    "function-name" = module.api.function_name
    "function-arn"  = module.api.function_arn
    "function-url"  = module.api.function_url
    "role-name"     = module.api.role_name
    "log-group"     = module.api.log_group_name
  }
}

resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = local.contract

  name        = "/${var.project}/${var.environment}/api/${each.key}"
  description = "Contrat de la couche app (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
