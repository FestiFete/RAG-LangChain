# Déplacements d'état (P7.2b, ADR-0063) : contrats publiés par le module contract-publish, sans recréation.

moved {
  from = aws_ssm_parameter.ci_contract
  to   = module.ci_contract.aws_ssm_parameter.this
}

moved {
  from = aws_ssm_parameter.contract
  to   = module.registry_contract.aws_ssm_parameter.this
}
