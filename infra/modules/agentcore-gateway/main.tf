# Une Gateway AgentCore (MCP) devant la Lambda d'outils (P8.2, ADR-0074).
#
#   appelant (SigV4, bedrock-agentcore:InvokeGateway) ──► Gateway MCP ──► rôle de la Gateway ──► Lambda d'outils
#
# Entrée : AWS_IAM (SigV4). Aucun jeton, aucun fournisseur d'identité : seul un principal IAM du compte autorisé
# à InvokeGateway sur CETTE Gateway peut lister ou appeler les outils (l'administrateur aujourd'hui, le rôle du
# Runtime en P8.5). Sortie : le rôle de la Gateway (GATEWAY_IAM_ROLE), qui ne peut invoquer QUE la Lambda d'outils.

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
}

# --- Rôle de la Gateway (sortie) ----------------------------------------------------------------------------
data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock-agentcore.amazonaws.com"]
    }

    # Confused deputy : seule une Gateway de CE compte, et de CE nom, peut endosser le rôle.
    # L'identifiant d'une Gateway est « <nom>-<suffixe> », inconnu avant sa création : d'où le motif.
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:bedrock-agentcore:${local.region}:${local.account_id}:gateway/${var.name}-*"]
    }
  }
}

resource "aws_iam_role" "this" {
  name                 = var.name
  description          = "Rôle de la Gateway ${var.name} : invoque la Lambda d'outils, et rien d'autre"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  permissions_boundary = var.permissions_boundary_arn # même plafond que les autres rôles du projet (ADR-0060)
}

data "aws_iam_policy_document" "permissions" {
  statement {
    sid       = "InvokeToolsFunction"
    actions   = ["lambda:InvokeFunction"]
    resources = [var.tools_function_arn]
  }
}

resource "aws_iam_role_policy" "this" {
  name   = "invoke-tools"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.permissions.json
}

# Un rôle tout neuf met quelques secondes à être endossable : AgentCore le vérifie en créant la cible, et refuse
# trop tôt (« Gateway service is not authorized to perform AssumeRole on Gateway role »). Constaté au premier apply.
resource "time_sleep" "role_propagation" {
  create_duration = "20s"

  triggers = {
    role_arn = aws_iam_role.this.arn
    policy   = aws_iam_role_policy.this.policy
  }
}

# --- Gateway (entrée) ---------------------------------------------------------------------------------------
resource "aws_bedrockagentcore_gateway" "this" {
  name        = var.name
  description = var.description
  role_arn    = aws_iam_role.this.arn

  authorizer_type = "AWS_IAM" # SigV4 : l'autorisation est une politique IAM sur l'appelant
  protocol_type   = "MCP"

  protocol_configuration {
    mcp {
      instructions = var.instructions
      # Pas de recherche sémantique des outils (search_type) : 2 outils, le LLM les voit tous.
    }
  }

  # Ni exception_level = "DEBUG" (les erreurs détaillées partiraient vers l'appelant), ni clé KMS propre
  # (chiffrement par une clé AWS : la Gateway ne stocke que sa configuration, aucune donnée de visiteur).

  depends_on = [aws_iam_role_policy.this] # le rôle doit pouvoir invoquer la Lambda avant la première cible
}

# --- Cible : les outils de la Lambda ------------------------------------------------------------------------
# Le LLM voit les outils sous le nom « <cible>___<outil> » ; la Lambda retire le préfixe (rag_tools.handler).
resource "aws_bedrockagentcore_gateway_target" "tools" {
  name               = var.target_name
  gateway_identifier = aws_bedrockagentcore_gateway.this.gateway_id
  description        = "Outils de la Lambda ${var.tools_function_name}"

  depends_on = [time_sleep.role_propagation]

  credential_provider_configuration {
    gateway_iam_role {}
  }

  target_configuration {
    mcp {
      lambda {
        lambda_arn = var.tools_function_arn

        tool_schema {
          dynamic "inline_payload" {
            for_each = var.tool_schemas
            content {
              name        = inline_payload.value.name
              description = inline_payload.value.description

              input_schema {
                type = "object"

                dynamic "property" {
                  for_each = inline_payload.value.inputSchema.properties
                  content {
                    name        = property.key
                    type        = property.value.type
                    description = property.value.description
                    required    = contains(inline_payload.value.inputSchema.required, property.key)
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
