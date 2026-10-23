output "runtime_id" {
  description = "Identifiant du Runtime (« <nom>-<suffixe> »)."
  value       = aws_bedrockagentcore_agent_runtime.this.agent_runtime_id
}

output "runtime_arn" {
  description = "ARN du Runtime (InvokeAgentRuntime)."
  value       = aws_bedrockagentcore_agent_runtime.this.agent_runtime_arn
}

output "runtime_version" {
  description = "Dernière version du Runtime."
  value       = aws_bedrockagentcore_agent_runtime.this.agent_runtime_version
}

output "endpoint_name" {
  description = "Nom de l'endpoint servi au public (qualificatif d'InvokeAgentRuntime)."
  value       = aws_bedrockagentcore_agent_runtime_endpoint.live.name
}

output "endpoint_arn" {
  description = "ARN de l'endpoint servi au public."
  value       = aws_bedrockagentcore_agent_runtime_endpoint.live.agent_runtime_endpoint_arn
}

output "role_name" {
  description = "Nom du rôle d'exécution."
  value       = aws_iam_role.this.name
}

output "log_group_name" {
  description = "Groupe de journaux de l'endpoint servi au public (créé par AgentCore : « <identifiant>-<endpoint> »)."
  value       = "/aws/bedrock-agentcore/runtimes/${aws_bedrockagentcore_agent_runtime.this.agent_runtime_id}-${aws_bedrockagentcore_agent_runtime_endpoint.live.name}"
}
