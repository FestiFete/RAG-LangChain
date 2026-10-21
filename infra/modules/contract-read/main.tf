# Module « contract-read » : lit le CONTRAT publié par une autre couche (ADR-0027, ADR-0063), jamais son état.
# Même convention de chemin que contract-publish ; une clé absente fait échouer le plan (dépendance visible).

locals {
  path = var.component == null ? "/${var.project}/${var.scope}" : "/${var.project}/${var.scope}/${var.component}"
}

data "aws_ssm_parameter" "this" {
  for_each = toset(var.keys)
  name     = "${local.path}/${each.key}"
}
