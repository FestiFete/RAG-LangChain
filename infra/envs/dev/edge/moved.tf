# Déplacements d'état (P7.2b, ADR-0063) : la logique est passée dans le module de couche, sans recréer
# aucune ressource. Ces blocs peuvent être retirés une fois appliqués partout où cet état existe.

moved {
  from = module.waf
  to   = module.layer.module.waf
}

moved {
  from = module.frontend
  to   = module.layer.module.frontend
}

moved {
  from = aws_pricingplanmanager_subscription.cloudfront
  to   = module.layer.aws_pricingplanmanager_subscription.cloudfront
}

moved {
  from = aws_ssm_parameter.contract
  to   = module.layer.module.contract.aws_ssm_parameter.this
}
