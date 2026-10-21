output "budget_name" {
  description = "Budget mensuel du compte."
  value       = module.budget_guard.budget_name
}

output "protected_role_names" {
  description = "Rôles que le coupe-circuit prive de Bedrock à 100 % du budget."
  value       = [for p in data.aws_ssm_parameter.api_role : nonsensitive(p.value)]
}

output "reset_command" {
  description = "Remise en état après déclenchement : remonter d'abord la limite, PUIS réinitialiser (ADR-0054)."
  value       = "aws budgets execute-budget-action --account-id ${data.aws_caller_identity.current.account_id} --budget-name ${module.budget_guard.budget_name} --action-id ${module.budget_guard.action_id} --execution-type RESET_BUDGET_ACTION"
}
