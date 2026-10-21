output "budget_name" {
  description = "Nom du budget mensuel."
  value       = aws_budgets_budget.monthly.name
}

output "action_id" {
  description = "Identifiant de l'action de coupe-circuit (réinitialisation : aws budgets execute-budget-action)."
  value       = aws_budgets_budget_action.deny_bedrock.action_id
}

output "deny_policy_arn" {
  description = "Politique de refus de Bedrock (attachée aux rôles protégés au-delà du seuil)."
  value       = aws_iam_policy.deny_bedrock.arn
}
