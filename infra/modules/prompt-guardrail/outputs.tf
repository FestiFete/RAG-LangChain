output "id" {
  description = "Identifiant du guardrail (RAG_GUARDRAIL_ID du BFF)."
  value       = aws_bedrock_guardrail.this.guardrail_id
}

output "arn" {
  description = "ARN du guardrail."
  value       = aws_bedrock_guardrail.this.guardrail_arn
}

output "version" {
  description = "Version publiée appelée par le BFF (RAG_GUARDRAIL_VERSION)."
  value       = aws_bedrock_guardrail_version.this.version
}

output "mode" {
  description = "Mode du filtre (RAG_GUARDRAIL_MODE du BFF)."
  value       = var.mode
}

output "apply_resource_arns" {
  description = "Ressources de bedrock:ApplyGuardrail : le guardrail et, en STANDARD, le profil dans chaque région de destination."
  value       = concat([aws_bedrock_guardrail.this.guardrail_arn], local.profile_arns)
}
