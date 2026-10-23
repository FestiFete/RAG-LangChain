output "gateway_id" {
  description = "Identifiant de la Gateway."
  value       = aws_bedrockagentcore_gateway.this.gateway_id
}

output "gateway_arn" {
  description = "ARN de la Gateway (ressource des politiques bedrock-agentcore:InvokeGateway)."
  value       = aws_bedrockagentcore_gateway.this.gateway_arn
}

output "gateway_url" {
  description = "Point d'entrée MCP de la Gateway."
  value       = aws_bedrockagentcore_gateway.this.gateway_url
}

output "role_name" {
  description = "Nom du rôle de la Gateway."
  value       = aws_iam_role.this.name
}

output "target_id" {
  description = "Identifiant de la cible des outils."
  value       = aws_bedrockagentcore_gateway_target.tools.target_id
}

output "policy_engine_id" {
  description = "Identifiant du moteur de politiques (les politiques Cedar s'y rattachent)."
  value       = aws_bedrockagentcore_policy_engine.this.policy_engine_id
}

output "policy_engine_arn" {
  description = "ARN du moteur de politiques."
  value       = aws_bedrockagentcore_policy_engine.this.policy_engine_arn
}

output "target_name" {
  description = "Nom de la cible des outils (préfixe « <cible>___<outil> », aussi dans les actions Cedar)."
  value       = aws_bedrockagentcore_gateway_target.tools.name
}
