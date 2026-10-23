# La politique du dépôt est devenue facultative (P8.5c, ADR-0080) : la ressource existante devient l'instance [0].
moved {
  from = aws_ecr_repository_policy.this
  to   = aws_ecr_repository_policy.this[0]
}
