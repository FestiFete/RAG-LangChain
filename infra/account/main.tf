# Couche « account » : ce qui vaut pour TOUT le compte (ADR-0061, constats d'audit ARC-F2, MOD-F7, TF-F4).
# Le budget mensuel et le coupe-circuit (ADR-0054) protègent les rôles qui appellent Bedrock dans CHAQUE
# environnement ; Transaction Search (P8.8, ADR-0085) envoie les traces de tout le compte dans CloudWatch.
# Couche appliquée à la main par l'administrateur, comme shared : la CI ne peut pas désarmer ce qui la surveille.

# Créé une fois hors de Terraform (aws ssm put-parameter) : l'adresse n'apparaît pas dans le dépôt.
data "aws_ssm_parameter" "alert_email" {
  name = "/${var.project}/shared/alert-email"
}

# Les rôles que le coupe-circuit coupe, lus dans les contrats publiés (ADR-0027) : ceux qui appellent Bedrock (agent sur
# AgentCore Runtime, outils pour les embeddings) et celui qui appelle le Runtime (bff, C1, ADR-0093). Seules les couches
# PRÉSENTES comptent : un environnement en cours de construction n'a pas encore toutes ses couches.
# Un chemin PAR COUCHE, jamais tout /rag, et sans déchiffrer : lire /rag entier avait copié en clair les clés LangFuse
# (SecureString) dans l'état de cette couche (constat d'audit TF-F10, 2026-10-23).
data "aws_ssm_parameters_by_path" "contracts" {
  for_each = toset([for pair in setproduct(var.environments, concat(var.bedrock_components, var.runtime_caller_components)) : "/${var.project}/${pair[0]}/${pair[1]}"])

  path            = each.key
  with_decryption = false # un contrat n'a rien de secret ; un SecureString resterait chiffré
}

locals {
  contract_names = flatten([for d in data.aws_ssm_parameters_by_path.contracts : d.names])
  protected_roles = sort(flatten([
    for d in data.aws_ssm_parameters_by_path.contracts : [
      for i, name in d.names : nonsensitive(d.values[i]) if endswith(name, "/role-name")
    ]
  ]))
}

# Un environnement sans aucun rôle protégé : sa dépense Bedrock échapperait au coupe-circuit.
check "every_environment_is_protected" {
  assert {
    condition = alltrue([
      for env in var.environments :
      anytrue([for c in var.bedrock_components : contains(local.contract_names, "/${var.project}/${env}/${c}/role-name")])
    ])
    error_message = "Un environnement de var.environments n'a publié aucun rôle qui appelle Bedrock (contrats agent, tools) : il n'est pas protégé."
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# --- Notifications du budget (sujet propre au compte, indépendant de chaque environnement) ---------------------
resource "aws_sns_topic" "budget" {
  # checkov:skip=CKV_AWS_26:Budgets ne peut publier vers un sujet chiffré qu'avec une clé KMS dédiée (~1 $/mois) ; messages sans donnée sensible (montants, seuils).
  name = "${var.project}-account-budget"
}

data "aws_iam_policy_document" "budget_topic" {
  statement {
    sid       = "AllowBudgetsToPublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.budget.arn]

    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }

  # Cost Anomaly Detection publie aussi sur ce sujet (moniteur du projet, plus bas ; C1, ADR-0093).
  statement {
    sid       = "AllowCostAnomalyDetectionToPublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.budget.arn]

    principals {
      type        = "Service"
      identifiers = ["costalerts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "budget" {
  arn    = aws_sns_topic.budget.arn
  policy = data.aws_iam_policy_document.budget_topic.json
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.budget.arn
  protocol  = "email"
  endpoint  = data.aws_ssm_parameter.alert_email.value # reste sensible : masqué dans le plan
}

# --- Budget et coupe-circuit du compte (ADR-0054) ----------------------------------------------------------
module "budget_guard" {
  source = "../modules/budget-guard"

  name                 = "${var.project}-account"
  monthly_limit_usd    = var.monthly_budget_usd
  protected_role_names = local.protected_roles
  alerts_topic_arn     = aws_sns_topic.budget.arn

  depends_on = [aws_sns_topic_policy.budget] # Budgets vérifie qu'il peut publier
}

# --- Coûts du projet : étiquettes de répartition et moniteur d'anomalies (C1, ADR-0093) ------------------------
# Les étiquettes posées par chaque couche (default_tags) ne servent à la facturation qu'une fois ACTIVÉES. Effet à partir
# de l'activation : les coûts passés ne sont pas réétiquetés. Bedrock n'en porte qu'à travers les profils d'inférence
# d'application (couches agent et tools) : avec un profil système eu.*, son coût échapperait au moniteur.
# Cost Explorer est un service global (API en us-east-1) : le fournisseur s'y adresse lui-même, sans alias (Q15).
resource "aws_ce_cost_allocation_tag" "project" {
  for_each = toset(var.cost_allocation_tags)

  tag_key = each.value
  status  = "Active"
}

# Le moniteur AWS par défaut (par service, tout le compte) reste en place (Q21) ; celui-ci ne regarde que le projet.
resource "aws_ce_anomaly_monitor" "project" {
  name         = "${var.project}-project"
  monitor_type = "CUSTOM"

  # Le fournisseur relit la spécification avec toutes ses clés, nulles comprises : les écrire évite un faux écart.
  monitor_specification = jsonencode({
    And               = null
    CostCategories    = null
    Dimensions        = null
    Not               = null
    Or                = null
    ProductAttributes = null
    Tags = {
      # Cost Explorer préfixe les étiquettes posées par l'utilisateur : écrire « user:Project » tel que l'API
      # le renvoie, sinon chaque plan voit un écart et remplace le moniteur (dérive constatée en C1d).
      Key          = "user:Project"
      Values       = [var.project]
      MatchOptions = ["EQUALS"]
    }
  })

  depends_on = [aws_ce_cost_allocation_tag.project] # un moniteur par étiquette exige l'étiquette active
}

resource "aws_ce_anomaly_subscription" "project" {
  name             = "${var.project}-project"
  frequency        = "IMMEDIATE" # obligatoire pour un sujet SNS : une alerte par anomalie, sans attendre le résumé
  monitor_arn_list = [aws_ce_anomaly_monitor.project.arn]

  subscriber {
    type    = "SNS"
    address = aws_sns_topic.budget.arn
  }

  threshold_expression {
    dimension {
      key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
      match_options = ["GREATER_THAN_OR_EQUAL"]
      values        = [tostring(var.anomaly_threshold_usd)]
    }
  }

  depends_on = [aws_sns_topic_policy.budget] # Cost Anomaly Detection vérifie qu'il peut publier
}

# --- Transaction Search (P8.8, ADR-0085) : les traces de tout le compte dans CloudWatch Logs -----------------
# Préalable à AgentCore Observability : sans lui, ni traces de l'agent, de la Gateway et de la mémoire, ni tableau de
# bord GenAI Observability. Réglage du COMPTE, par région : X-Ray écrit chaque trace dans le groupe aws/spans (au prix
# des traces, 0,35 $/Go), et en indexe une part pour la recherche (1 % gratuit). Le préfixe « aws/ » est réservé :
# X-Ray crée lui-même aws/spans, avec 30 jours de conservation (constaté ; Terraform ne peut pas le créer avant).
# ⚠️ Retirer ces ressources de Terraform ne désactive rien : « everything.sh down » remet la destination à XRay.
locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
}

# X-Ray, et lui seul, pour CE compte, écrit dans aws/spans (et dans le groupe d'Application Signals).
data "aws_iam_policy_document" "xray_spans" {
  statement {
    sid     = "TransactionSearchXRayAccess"
    actions = ["logs:PutLogEvents"]
    resources = [
      "arn:aws:logs:${local.region}:${local.account_id}:log-group:aws/spans:*",
      "arn:aws:logs:${local.region}:${local.account_id}:log-group:/aws/application-signals/data:*",
    ]

    principals {
      type        = "Service"
      identifiers = ["xray.amazonaws.com"]
    }

    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:xray:${local.region}:${local.account_id}:*"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_cloudwatch_log_resource_policy" "xray_spans" {
  policy_name     = "TransactionSearchXRayAccess"
  policy_document = data.aws_iam_policy_document.xray_spans.json
}

resource "aws_xray_trace_segment_destination" "this" {
  destination = "CloudWatchLogs"

  depends_on = [aws_cloudwatch_log_resource_policy.xray_spans] # X-Ray vérifie qu'il peut écrire
}

# La règle « Default » existe dans tout compte : Terraform en fixe le pourcentage.
resource "aws_xray_indexing_rule" "default" {
  name = "Default"

  rule {
    probabilistic {
      desired_sampling_percentage = var.trace_indexing_percent
    }
  }

  depends_on = [aws_xray_trace_segment_destination.this]
}

# --- Piste CloudTrail : qui appelle l'agent, ses outils et sa mémoire (P8.10, ADR-0087) ----------------------
# L'historique de CloudTrail (90 jours, gratuit) ne garde que les événements de GESTION. Les appels à l'agent
# (InvokeAgentRuntime), aux outils (InvokeGateway) et à la mémoire sont des événements de DONNÉES : sans piste,
# personne ne voit les tentatives refusées. Décision du 2026-10-23 : AgentCore seulement, 90 jours dans S3.
# Ni Browser ni Code Interpreter : hors du chemin public (ateliers P8.13).
locals {
  trail_name   = "${var.project}-account"
  trail_arn    = "arn:aws:cloudtrail:${local.region}:${local.account_id}:trail/${local.trail_name}"
  trail_bucket = "${var.project}-cloudtrail-${local.account_id}-${local.region}"
  # Événements de données d'AgentCore (sélecteurs avancés seulement), SAUF le chemin normal : ces événements
  # portent les corps des requêtes et des réponses (constaté : InvokeGateway enregistre la requête JSON-RPC et le
  # résultat de l'outil), donc la question du visiteur et les extraits. Les garder 90 jours contredirait la
  # promesse de la page (7 jours au plus, effaçables, ADR-0084). Le chemin normal est déjà tracé, sans contenu,
  # par nos journaux (BFF, Runtime) ; on garde TOUT autre appelant : administrateur, testeur, identifiants volés.
  sts_role = "arn:aws:sts::${local.account_id}:assumed-role"
  agentcore_data_events = {
    # l'agent et son endpoint : appelés normalement par le BFF
    "AWS::BedrockAgentCore::Runtime"         = [for env in var.environments : "${local.sts_role}/${var.project}-${env}-bff/"]
    "AWS::BedrockAgentCore::RuntimeEndpoint" = [for env in var.environments : "${local.sts_role}/${var.project}-${env}-bff/"]
    # les outils et la mémoire : appelés normalement par l'agent (rôle du Runtime)
    "AWS::BedrockAgentCore::Gateway" = [for env in var.environments : "${local.sts_role}/${var.project}-${env}-runtime/"]
    "AWS::BedrockAgentCore::Memory"  = [for env in var.environments : "${local.sts_role}/${var.project}-${env}-runtime/"]
  }
}

resource "aws_s3_bucket" "trail" {
  bucket        = local.trail_bucket
  force_destroy = true # « everything.sh down » détruit la couche : les journaux partent avec elle

  # checkov:skip=CKV_AWS_18:Les journaux d'accès d'un bucket de journaux d'audit écriraient dans un autre bucket, sans lecteur.
  # checkov:skip=CKV_AWS_21:Pas de versionnage : la validation des fichiers de la piste (empreintes signées) détecte toute modification.
  # checkov:skip=CKV_AWS_144:Pas de réplication inter-régions : démo, une seule région.
  # checkov:skip=CKV_AWS_145:SSE-S3 plutôt que KMS : une clé dédiée coûte ~1 $/mois ; les fichiers sont signés (validation).
  # checkov:skip=CKV2_AWS_62:Aucun traitement à déclencher au dépôt d'un fichier.
}

resource "aws_s3_bucket_public_access_block" "trail" {
  bucket                  = aws_s3_bucket.trail.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "trail" {
  bucket = aws_s3_bucket.trail.id
  rule {
    object_ownership = "BucketOwnerEnforced" # pas d'ACL : la politique du bucket décide seule
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "trail" {
  bucket = aws_s3_bucket.trail.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "trail" {
  bucket = aws_s3_bucket.trail.id

  rule {
    id     = "expire-after-90-days"
    status = "Enabled"
    filter {}
    expiration {
      days = var.trail_retention_days
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# CloudTrail, pour CETTE piste seulement (aws:SourceArn), vérifie l'ACL puis dépose ses fichiers ; jamais en HTTP.
data "aws_iam_policy_document" "trail_bucket" {
  statement {
    sid       = "CloudTrailAclCheck"
    actions   = ["s3:GetBucketAcl"]
    resources = [aws_s3_bucket.trail.arn]

    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceArn"
      values   = [local.trail_arn]
    }
  }

  statement {
    sid       = "CloudTrailWrite"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.trail.arn}/AWSLogs/${local.account_id}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceArn"
      values   = [local.trail_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-acl"
      values   = ["bucket-owner-full-control"]
    }
  }

  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.trail.arn, "${aws_s3_bucket.trail.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "trail" {
  bucket = aws_s3_bucket.trail.id
  policy = data.aws_iam_policy_document.trail_bucket.json

  depends_on = [aws_s3_bucket_public_access_block.trail]
}

resource "aws_cloudtrail" "this" {
  name                          = local.trail_name
  s3_bucket_name                = aws_s3_bucket.trail.id
  is_multi_region_trail         = true # gestion : toutes les régions (première copie gratuite)
  include_global_service_events = true # IAM, STS, CloudFront
  enable_log_file_validation    = true # empreintes signées : une modification des fichiers se voit

  # Gestion : tout (gratuit). Données : AgentCore seulement (0,10 $ pour 100 000 événements).
  advanced_event_selector {
    name = "Gestion"
    field_selector {
      field  = "eventCategory"
      equals = ["Management"]
    }
  }

  dynamic "advanced_event_selector" {
    for_each = local.agentcore_data_events
    content {
      name = "Donnees ${advanced_event_selector.key}, hors chemin normal"
      field_selector {
        field  = "eventCategory"
        equals = ["Data"]
      }
      field_selector {
        field  = "resources.type"
        equals = [advanced_event_selector.key]
      }
      field_selector {
        field           = "userIdentity.arn"
        not_starts_with = advanced_event_selector.value
      }
    }
  }

  depends_on = [aws_s3_bucket_policy.trail] # CloudTrail vérifie qu'il peut écrire

  # checkov:skip=CKV_AWS_35:SSE-S3 plutôt que KMS (clé dédiée ~1 $/mois) ; fichiers signés (validation).
  # checkov:skip=CKV_AWS_252:Pas de notification SNS à chaque fichier : personne ne la lirait.
  # checkov:skip=CKV2_AWS_10:Pas d'envoi vers CloudWatch Logs : ingestion payante pour des événements déjà dans S3.
}

# --- Contrat publié (ADR-0027) -----------------------------------------------------------------------------
module "contract" {
  source = "../modules/contract-publish"

  project     = var.project
  scope       = "account"
  description = "Contrat de la couche account"
  values = {
    "budget-name"      = module.budget_guard.budget_name
    "budget-action-id" = module.budget_guard.action_id
    "budget-topic-arn" = aws_sns_topic.budget.arn
    "trail-bucket"     = aws_s3_bucket.trail.id
  }
}
