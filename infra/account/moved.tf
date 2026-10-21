# Déplacements d'état (P7.2b, ADR-0063) : contrat publié par le module contract-publish, sans recréation.

moved {
  from = aws_ssm_parameter.contract
  to   = module.contract.aws_ssm_parameter.this
}
