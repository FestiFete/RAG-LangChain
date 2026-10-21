# Module « contract-publish » : publie le CONTRAT d'une couche dans SSM Parameter Store (ADR-0027, ADR-0063).
# La convention de chemin /<projet>/<portée>/<composant>/<clé> est écrite ICI, une seule fois : une couche
# consommatrice la lit avec contract-read, sans recopier de chemin.

locals {
  path = var.component == null ? "/${var.project}/${var.scope}" : "/${var.project}/${var.scope}/${var.component}"
}

resource "aws_ssm_parameter" "this" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = var.values

  name        = "${local.path}/${each.key}"
  description = "${var.description} : ${each.key}"
  type        = "String" # valeurs NON secrètes par conception ; un secret va en SecureString, hors Terraform
  value       = each.value
}
