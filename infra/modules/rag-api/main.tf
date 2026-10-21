# Module « rag-api » : la Lambda de l'agent, son rôle IAM au plus juste, ses journaux et sa Function URL
# (ADR-0024, ADR-0047). Il ne connaît ni l'environnement ni le compte : tout lui est passé en paramètres.

data "aws_caller_identity" "current" {}

# --- Journaux ------------------------------------------------------------------------------------------
# Créé par Terraform (et non par Lambda au premier appel) : la conservation est maîtrisée, et le rôle n'a pas
# besoin du droit logs:CreateLogGroup.
resource "aws_cloudwatch_log_group" "this" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = var.log_retention_days

  # checkov:skip=CKV_AWS_158:Chiffrement par défaut de CloudWatch Logs ; aucune donnée personnelle journalisée (longueur de la question, pas son contenu) ; clé KMS dédiée ~1 $/mois.
  # checkov:skip=CKV_AWS_338:Conservation courte voulue (minimisation des données, coût) ; les métriques et alarmes (P5) gardent l'historique utile.
}

# --- Rôle d'exécution -------------------------------------------------------------------------------------
data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }

    # Confused deputy : seul le service Lambda agissant pour CE compte peut endosser le rôle.
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_iam_role" "this" {
  name                 = var.function_name
  description          = "Rôle d'exécution de la Lambda ${var.function_name} (moindre privilège)"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  permissions_boundary = var.permissions_boundary_arn # plafond imposé par la CI (ADR-0060)
}

data "aws_iam_policy_document" "permissions" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.this.arn}:*"]
  }

  # Converse et les embeddings passent par un profil d'inférence (eu.…) …
  statement {
    sid       = "InvokeViaInferenceProfiles"
    actions   = ["bedrock:InvokeModel"]
    resources = var.bedrock_inference_profile_arns
  }

  # … qui route vers le modèle dans l'une des régions du profil : il faut aussi le droit sur le modèle,
  # mais UNIQUEMENT quand l'appel passe par l'un de nos profils (pas d'appel direct au modèle).
  statement {
    sid       = "InvokeFoundationModelsOnlyThroughProfiles"
    actions   = ["bedrock:InvokeModel"]
    resources = var.bedrock_foundation_model_arns

    condition {
      test     = "StringLike"
      variable = "bedrock:InferenceProfileArn"
      values   = var.bedrock_inference_profile_arns
    }
  }

  # Recherche filtrée avec métadonnées : QueryVectors + GetVectors (exigé dès que filtre ou métadonnées).
  statement {
    sid       = "QueryVectorIndex"
    actions   = ["s3vectors:QueryVectors", "s3vectors:GetVectors"]
    resources = [var.vector_index_arn]
  }

  # Secrets lus au démarrage (SecureString chiffrés par la clé gérée aws/ssm : la politique de cette clé autorise
  # le déchiffrement via SSM pour les identités du compte, aucun droit KMS n'est nécessaire ici).
  dynamic "statement" {
    for_each = length(var.readable_ssm_parameter_arns) > 0 ? [1] : []
    content {
      sid       = "ReadOwnParameters"
      actions   = ["ssm:GetParameter"]
      resources = var.readable_ssm_parameter_arns
    }
  }
}

resource "aws_iam_role_policy" "this" {
  name   = "least-privilege"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.permissions.json
}

# --- Fonction ---------------------------------------------------------------------------------------------
resource "aws_lambda_function" "this" {
  # Chaque déploiement PUBLIE une version immuable et numérotée (ADR-0065) : c'est elle qu'on évalue, sert ou
  # restaure. $LATEST n'est plus jamais servi aux visiteurs.
  publish = true

  function_name = var.function_name
  description   = "Agent RAG sur la Constitution de 1958 (rag_app.handler)"
  role          = aws_iam_role.this.arn
  package_type  = "Image"
  image_uri     = var.image_uri
  architectures = [var.architecture]
  memory_size   = var.memory_size
  timeout       = var.timeout

  # -1 = pas de réservation (le provider l'exprime ainsi) ; sinon, N exécutions réservées et plafonnées.
  # Risque accepté (ADR-0043) : null tant que le quota du compte est à 10 ; la limite du compte plafonne alors.
  reserved_concurrent_executions = coalesce(var.reserved_concurrency, -1)

  environment {
    variables = var.environment_variables
  }

  # Journaux JSON (ADR-0052) : les champs `extra` du code deviennent des clés de premier niveau, découvertes
  # automatiquement par Logs Insights ; filtrage par niveau fait par Lambda.
  logging_config {
    log_format            = "JSON"
    application_log_level = "INFO"
    system_log_level      = "INFO" # platform.start / platform.report (durées, mémoire, démarrage à froid)
    log_group             = aws_cloudwatch_log_group.this.name
  }

  # checkov:skip=CKV_AWS_116:Invocation synchrone (Function URL) : une file de lettres mortes ne sert qu'aux invocations asynchrones.
  # checkov:skip=CKV_AWS_117:Aucune ressource privée à joindre ; un VPC imposerait NAT ou points de terminaison (coût) sans gain.
  # checkov:skip=CKV_AWS_173:Variables d'environnement sans secret (identifiants de modèles, noms de ressources) ; les secrets iront dans SSM SecureString (P5).
  # checkov:skip=CKV_AWS_272:La signature de code ne s'applique pas aux images de conteneur ; intégrité garantie par l'empreinte sha256.
  # checkov:skip=CKV_AWS_50:Traces applicatives par LangFuse (P5) ; X-Ray sans instrumentation du SDK n'apporterait que la durée globale.

  depends_on = [aws_iam_role_policy.this] # les droits existent avant la première invocation
}

# --- Alias servi aux visiteurs (ADR-0065) ----------------------------------------------------------------------
# Terraform crée l'alias, mais ne le DÉPLACE pas : la CI publie une version, l'évalue en l'appelant par son
# numéro, puis repointe l'alias (scripts/promote.sh). Revenir en arrière = repointer l'alias, en quelques
# secondes, sans reconstruire ni redéployer.
resource "aws_lambda_alias" "live" {
  name             = var.alias_name
  description      = "Version servie par la Function URL (déplacée par la CI après évaluation)"
  function_name    = aws_lambda_function.this.function_name
  function_version = aws_lambda_function.this.version # seulement à la création

  lifecycle {
    ignore_changes = [function_version]
  }
}

# --- Function URL -----------------------------------------------------------------------------------------
# Authentification IAM : un appel non signé est refusé ; seul CloudFront (OAC) a le droit de l'appeler. Elle
# porte sur l'ALIAS : ce qui est servi est la version désignée, jamais $LATEST.
resource "aws_lambda_function_url" "this" {
  function_name      = aws_lambda_function.this.function_name
  qualifier          = aws_lambda_alias.live.name
  authorization_type = "AWS_IAM"
  invoke_mode        = "BUFFERED" # réponse complète, sans streaming (ADR-0039)
}
