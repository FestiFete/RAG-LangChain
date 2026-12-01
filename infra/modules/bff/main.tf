# Module « bff » : la Lambda mince entre CloudFront et l'agent sur AgentCore Runtime (P8.6b, ADR-0082).
#
#   CloudFront (OAC) ──► Function URL (AWS_IAM, alias « live ») ──► BFF ──SigV4──► Runtime (endpoint « live »)
#
# Même forme que l'ancienne Lambda d'agent (module rag-api) : alias « live », Function URL sur l'alias, journaux
# JSON. La couche edge peut donc pointer l'une ou l'autre sans changer de logique (bascule P8.6c).
# Un paquet zip construit au plan (stdlib + boto3 du runtime) : ni image, ni dépendance.

data "aws_caller_identity" "current" {}

# --- Paquet ----------------------------------------------------------------------------------------------
# Chaque fichier .py du paquet est écrit EXPLICITEMENT dans le zip, sous <package>/ (comme rag-tools).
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

  # checkov:skip=CKV_AWS_158:Chiffrement par défaut de CloudWatch Logs ; aucun contenu journalisé (longueur de la question, codes, durées) ; clé KMS dédiée ~1 $/mois.
  # checkov:skip=CKV_AWS_338:Conservation courte voulue (minimisation des données, coût).
}

# --- Rôle d'exécution : le SEUL que le Runtime accepte (politique de ressource, couche agent) -----------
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
  description          = "Rôle du BFF ${var.function_name} : ses journaux et InvokeAgentRuntime sur l'agent, rien d'autre"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  permissions_boundary = var.permissions_boundary_arn # même plafond que les autres rôles du projet (ADR-0060)
}

data "aws_iam_policy_document" "permissions" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.this.arn}:*"]
  }

  # Traçage actif (P8.8, ADR-0085) : le BFF ouvre la trace, que le Runtime poursuit. Actions sans ressource.
  statement {
    sid       = "WriteTraces"
    actions   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords"]
    resources = ["*"]
  }

  # InvokeAgentRuntime porte à la fois sur le Runtime et sur l'endpoint : les deux, et seulement « live ».
  statement {
    sid       = "InvokeAgentLive"
    actions   = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = [var.runtime_arn, "${var.runtime_arn}/runtime-endpoint/${var.runtime_qualifier}"]
  }

  # Filtre d'attaques de prompt sur la question (C2, ADR-0096) : CE guardrail et, au niveau STANDARD, son profil
  # inter-régions dans chaque région de destination.
  dynamic "statement" {
    for_each = var.guardrail == null ? [] : [var.guardrail]
    content {
      sid       = "ScreenQuestions"
      actions   = ["bedrock:ApplyGuardrail"]
      resources = statement.value.resource_arns
    }
  }
}

resource "aws_iam_role_policy" "this" {
  name   = "bff"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.permissions.json
}

# --- Fonction ---------------------------------------------------------------------------------------------
resource "aws_lambda_function" "this" {
  # Chaque déploiement publie une version immuable, servie par l'alias « live » (ADR-0065).
  publish = true

  function_name    = var.function_name
  description      = "BFF : CloudFront → agent sur AgentCore Runtime (${var.package_name}.handler)"
  role             = aws_iam_role.this.arn
  runtime          = var.runtime
  handler          = "${var.package_name}.handler.handler"
  filename         = data.archive_file.package.output_path
  source_code_hash = data.archive_file.package.output_base64sha256
  architectures    = ["arm64"]
  memory_size      = var.memory_size
  timeout          = var.timeout

  # Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : N questions traitées en même temps, pas plus.
  reserved_concurrent_executions = coalesce(var.reserved_concurrency, -1)

  environment {
    variables = merge({
      RAG_RUNTIME_ARN       = var.runtime_arn
      RAG_RUNTIME_QUALIFIER = var.runtime_qualifier
      # La Lambda répond avant d'être coupée : 5 s de marge, plus les 3 s que le filtre peut prendre au pire.
      RAG_RUNTIME_READ_TIMEOUT_S = tostring(var.timeout - 5 - (var.guardrail == null ? 0 : 3))
      RAG_GUARDRAIL_MODE         = var.guardrail == null ? "off" : var.guardrail.mode
      }, var.guardrail == null ? {} : {
      RAG_GUARDRAIL_ID      = var.guardrail.id
      RAG_GUARDRAIL_VERSION = var.guardrail.version
    })
  }

  # Traçage ACTIF (P8.8, ADR-0085), indispensable : botocore transmet au Runtime l'en-tête X-Amzn-Trace-Id de la
  # Lambda. En mode PassThrough, il porte « Sampled=0 », et ADOT, qui suit la décision du parent, jette alors
  # TOUTES les traces de l'agent (constaté). Actif, la Lambda échantillonne : la trace va du BFF jusqu'aux outils.
  tracing_config {
    mode = "Active"
  }

  # Journaux JSON (ADR-0052) : les champs `extra` deviennent des clés de premier niveau dans Logs Insights.
  logging_config {
    log_format            = "JSON"
    application_log_level = "INFO"
    system_log_level      = "INFO"
    log_group             = aws_cloudwatch_log_group.this.name
  }

  # checkov:skip=CKV_AWS_116:Invocation synchrone (Function URL) : une file de lettres mortes ne sert qu'aux invocations asynchrones.
  # checkov:skip=CKV_AWS_117:Aucune ressource privée à joindre ; un VPC imposerait NAT ou points de terminaison (coût) sans gain.
  # checkov:skip=CKV_AWS_173:Variables d'environnement sans secret (ARN du Runtime, nom d'endpoint, délai).
  # checkov:skip=CKV_AWS_272:Paquet construit par Terraform depuis le dépôt (revu en PR) ; la signature de code exigerait un profil Signer, sans gain pour un seul mainteneur.

  depends_on = [aws_iam_role_policy.this] # les droits existent avant la première invocation
}

# --- Alias servi aux visiteurs (ADR-0065) ----------------------------------------------------------------------
# Il suit la dernière version publiée : le BFF ne fait que traduire, sans réponse à évaluer avant de le servir.
# Revenir en arrière = repointer l'alias sur la version précédente.
resource "aws_lambda_alias" "live" {
  name             = var.alias_name
  description      = "Version servie par la Function URL"
  function_name    = aws_lambda_function.this.function_name
  function_version = aws_lambda_function.this.version
}

# --- Function URL -----------------------------------------------------------------------------------------
# Authentification IAM : un appel non signé est refusé ; seul CloudFront (OAC, couche edge) aura le droit de
# l'appeler. Elle porte sur l'ALIAS.
resource "aws_lambda_function_url" "this" {
  function_name      = aws_lambda_function.this.function_name
  qualifier          = aws_lambda_alias.live.name
  authorization_type = "AWS_IAM"
  invoke_mode        = "BUFFERED" # réponse complète, sans streaming (ADR-0039)
}
