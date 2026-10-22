# Module « rag-tools » : la Lambda des OUTILS de l'agent (P8.1, ADR-0072), son rôle au plus juste et ses journaux.
# Un paquet zip construit au plan à partir du code Python (stdlib + boto3 du runtime) : ni image, ni dépendance.
# Aucune entrée publique : seule la Gateway AgentCore (P8.2) aura le droit de l'appeler.

data "aws_caller_identity" "current" {}

# --- Paquet ----------------------------------------------------------------------------------------------
# Chaque fichier .py du paquet est écrit EXPLICITEMENT dans le zip, sous <package>/ : ni __pycache__, ni fichier
# local oublié, et la même source donne le même zip partout (mode fixé) : le plan ne change que si le code change.
data "archive_file" "package" {
  type             = "zip"
  output_path      = "${path.root}/.terraform/${var.function_name}.zip" # .terraform/ est ignoré par git
  output_file_mode = "0644"

  dynamic "source" {
    for_each = fileset(var.source_dir, "*.py")
    content {
      content  = file("${var.source_dir}/${source.value}")
      filename = "${var.package_name}/${source.value}"
    }
  }
}

# --- Journaux ------------------------------------------------------------------------------------------
resource "aws_cloudwatch_log_group" "this" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = var.log_retention_days

  # checkov:skip=CKV_AWS_158:Chiffrement par défaut de CloudWatch Logs ; aucun contenu journalisé (outil, nombre d'extraits, durée) ; clé KMS dédiée ~1 $/mois.
  # checkov:skip=CKV_AWS_338:Conservation courte voulue (minimisation des données, coût).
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
  permissions_boundary = var.permissions_boundary_arn # même plafond que les autres rôles du projet (ADR-0060)
}

data "aws_iam_policy_document" "permissions" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.this.arn}:*"]
  }

  # get_article : liste des clés (ListVectors) puis lecture par clé (GetVectors) ; search_constitution :
  # QueryVectors (+ GetVectors, exigé dès que des métadonnées sont demandées). LECTURE seule, sur CET index.
  statement {
    sid       = "ReadVectorIndex"
    actions   = ["s3vectors:ListVectors", "s3vectors:GetVectors", "s3vectors:QueryVectors"]
    resources = [var.vector_index_arn]
  }

  # Embedding de la requête (search_constitution) : par le profil d'inférence « eu. » seulement…
  statement {
    sid       = "EmbedViaInferenceProfile"
    actions   = ["bedrock:InvokeModel"]
    resources = [var.embedding_inference_profile_arn]
  }

  # … qui route vers le modèle dans une région du profil : droit sur le modèle UNIQUEMENT par ce profil.
  statement {
    sid       = "EmbedFoundationModelOnlyThroughProfile"
    actions   = ["bedrock:InvokeModel"]
    resources = [var.embedding_foundation_model_arn]

    condition {
      test     = "StringLike"
      variable = "bedrock:InferenceProfileArn"
      values   = [var.embedding_inference_profile_arn]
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
  function_name    = var.function_name
  description      = "Outils de l'agent RAG : get_article, search_constitution (${var.package_name}.handler)"
  role             = aws_iam_role.this.arn
  runtime          = var.runtime
  handler          = "${var.package_name}.handler.handler"
  filename         = data.archive_file.package.output_path
  source_code_hash = data.archive_file.package.output_base64sha256
  architectures    = ["arm64"]
  memory_size      = var.memory_size
  timeout          = var.timeout

  # -1 = pas de réservation ; sinon, N exécutions réservées ET plafonnées.
  reserved_concurrent_executions = coalesce(var.reserved_concurrency, -1)

  environment {
    variables = var.environment_variables
  }

  # Journaux JSON (ADR-0052) : les champs `extra` deviennent des clés de premier niveau dans Logs Insights.
  logging_config {
    log_format            = "JSON"
    application_log_level = "INFO"
    system_log_level      = "INFO"
    log_group             = aws_cloudwatch_log_group.this.name
  }

  # checkov:skip=CKV_AWS_116:Invocation synchrone (Gateway AgentCore) : une file de lettres mortes ne sert qu'aux invocations asynchrones.
  # checkov:skip=CKV_AWS_117:Aucune ressource privée à joindre ; un VPC imposerait NAT ou points de terminaison (coût) sans gain.
  # checkov:skip=CKV_AWS_173:Variables d'environnement sans secret (noms de ressources, identifiant de modèle).
  # checkov:skip=CKV_AWS_272:Paquet construit par Terraform depuis le dépôt (revu en PR) ; la signature de code exigerait un profil Signer et une étape de signature, sans gain pour un seul mainteneur.
  # checkov:skip=CKV_AWS_50:Traces par AgentCore Observability (P8.8) au niveau de la Gateway ; X-Ray sans instrumentation n'apporterait que la durée globale.

  depends_on = [aws_iam_role_policy.this] # les droits existent avant la première invocation
}
