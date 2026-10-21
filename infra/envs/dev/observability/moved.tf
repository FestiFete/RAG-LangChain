# Déplacements d'état (P7.2b, ADR-0063) : la logique est passée dans le module de couche, sans recréer
# aucune ressource. Ces blocs peuvent être retirés une fois appliqués partout où cet état existe.

moved {
  from = module.observability
  to   = module.layer.module.observability
}

moved {
  from = aws_ssm_parameter.contract
  to   = module.layer.module.contract.aws_ssm_parameter.this
}
