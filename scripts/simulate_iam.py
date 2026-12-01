"""Vérifier les garde-fous IAM par le SIMULATEUR d'IAM, sur les politiques en place (P8.10, ADR-0087).

Le simulateur d'IAM évalue une demande (action, ressource, contexte) contre des politiques, sans rien exécuter.
On l'interroge de deux façons :

  - la LIMITE de permissions seule, avec une politique « tout autorisé » (« *:* ») : ce qu'un rôle du projet
    pourrait faire AU PIRE, si la CI lui donnait tous les droits (simulate-custom-policy) ;
  - le rôle de déploiement de la CI tel qu'il est (simulate-principal-policy) : ce qu'il peut faire à IAM ;
  - le rôle de PLAN (chaque pull request) : il décrit les ressources, sans lire les conversations.

Chaque ligne attend « allowed » ou un refus ; une seule surprise fait échouer le script (code de sortie 1).

    AWS_PROFILE=rag-dev uv run python scripts/simulate_iam.py
"""

import json
import sys

import boto3

ALLOW_ALL = json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]})


def main() -> int:
    session = boto3.Session()
    iam = session.client("iam")
    account = session.client("sts").get_caller_identity()["Account"]
    region = session.region_name or "eu-west-3"
    ssm = session.client("ssm", region_name=region)
    boundary_arn = ssm.get_parameter(Name="/rag/shared/ci/workload-boundary-arn")["Parameter"]["Value"]
    boundary = iam.get_policy_version(PolicyArn=boundary_arn, VersionId=iam.get_policy(
        PolicyArn=boundary_arn)["Policy"]["DefaultVersionId"])["PolicyVersion"]["Document"]
    deploy_role = f"arn:aws:iam::{account}:role/github-rag-ci-deploy"
    plan_role = f"arn:aws:iam::{account}:role/github-rag-ci-plan"
    runtime_logs = f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/rag_dev_agent-x-live"
    spans_logs = f"arn:aws:logs:{region}:{account}:log-group:aws/spans"
    memory = f"arn:aws:bedrock-agentcore:{region}:{account}:memory/rag_dev_memory-x"
    runtime = f"arn:aws:bedrock-agentcore:{region}:{account}:runtime/rag_dev_agent-x"
    breaker_arn = f"arn:aws:iam::{account}:policy/rag-account-deny-bedrock"
    breaker = iam.get_policy_version(PolicyArn=breaker_arn, VersionId=iam.get_policy(
        PolicyArn=breaker_arn)["Policy"]["DefaultVersionId"])["PolicyVersion"]["Document"]

    def role(name: str) -> str:
        return f"arn:aws:iam::{account}:role/{name}"

    model = f"arn:aws:bedrock:{region}:{account}:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0"
    guardrail = f"arn:aws:bedrock:{region}:{account}:guardrail/x"

    # (titre, attendu, simulation) : « allowed », sinon un refus (implicitDeny ou explicitDeny).
    def under_boundary(principal: str, action: str, resource: str) -> str:
        """Ce qu'un rôle pourrait faire avec TOUS les droits, plafonné par la limite."""
        reply = iam.simulate_custom_policy(
            PolicyInputList=[ALLOW_ALL], PermissionsBoundaryPolicyInputList=[json.dumps(boundary)],
            ActionNames=[action], ResourceArns=[resource],
            ContextEntries=[{"ContextKeyName": "aws:PrincipalArn", "ContextKeyValues": [role(principal)],
                             "ContextKeyType": "string"}])
        return reply["EvaluationResults"][0]["EvalDecision"]

    def with_breaker(action: str, resource: str) -> str:
        """Ce qu'un rôle avec TOUS les droits peut encore faire une fois le coupe-circuit attaché (ADR-0093)."""
        reply = iam.simulate_custom_policy(PolicyInputList=[ALLOW_ALL, json.dumps(breaker)],
                                           ActionNames=[action], ResourceArns=[resource])
        return reply["EvaluationResults"][0]["EvalDecision"]

    def deploy(action: str, resource: str, **context: str) -> str:
        """Ce que le rôle de déploiement de la CI peut faire, avec ses politiques réelles."""
        entries = [{"ContextKeyName": k.replace("__", ":"), "ContextKeyValues": [v], "ContextKeyType": "string"}
                   for k, v in context.items()]
        reply = iam.simulate_principal_policy(PolicySourceArn=deploy_role, ActionNames=[action],
                                              ResourceArns=[resource], ContextEntries=entries)
        return reply["EvaluationResults"][0]["EvalDecision"]

    def plan(action: str, resource: str) -> str:
        """Ce que le rôle de PLAN (chaque pull request) peut lire."""
        reply = iam.simulate_principal_policy(PolicySourceArn=plan_role, ActionNames=[action], ResourceArns=[resource])
        return reply["EvaluationResults"][0]["EvalDecision"]

    checks = [
        # --- La limite : Bedrock seulement pour les rôles protégés par le coupe-circuit -----------------------
        ("Runtime : appeler un modèle", True, lambda: under_boundary("rag-dev-runtime", "bedrock:InvokeModel", model)),
        ("Outils : appeler un modèle (embeddings)", True, lambda: under_boundary("rag-dev-tools", "bedrock:InvokeModel", model)),
        ("BFF avec tous les droits : appeler un modèle", False, lambda: under_boundary("rag-dev-bff", "bedrock:InvokeModel", model)),
        ("Gateway avec tous les droits : appeler un modèle", False, lambda: under_boundary("rag-dev-gateway", "bedrock:InvokeModel", model)),
        ("Testeur avec tous les droits : appeler un modèle", False, lambda: under_boundary("rag-dev-gateway-tester", "bedrock:InvokeModel", model)),
        ("Rôle hors liste (rag-x-runtime) : appeler un modèle", False, lambda: under_boundary("rag-x-runtime", "bedrock:InvokeModel", model)),
        # --- Le filtre d'attaques de prompt : le BFF seul applique un guardrail (C2, ADR-0096) -------------------
        ("BFF : appliquer un guardrail à la question", True, lambda: under_boundary("rag-dev-bff", "bedrock:ApplyGuardrail", guardrail)),
        ("Runtime avec tous les droits : appliquer un guardrail", False, lambda: under_boundary("rag-dev-runtime", "bedrock:ApplyGuardrail", guardrail)),
        ("Runtime avec tous les droits : supprimer un bucket", False, lambda: under_boundary("rag-dev-runtime", "s3:DeleteBucket", "arn:aws:s3:::rag-tfstate-x")),
        ("Runtime avec tous les droits : créer un utilisateur IAM", False, lambda: under_boundary("rag-dev-runtime", "iam:CreateUser", f"arn:aws:iam::{account}:user/x")),
        # --- Le coupe-circuit attaché : plus de modèle, plus d'appel du Runtime (ADR-0054, ADR-0093) -----------
        ("Coupe-circuit attaché : appeler un modèle", False, lambda: with_breaker("bedrock:InvokeModel", model)),
        ("Coupe-circuit attaché : appeler le Runtime (BFF)", False, lambda: with_breaker("bedrock-agentcore:InvokeAgentRuntime", runtime)),
        ("Coupe-circuit attaché : appliquer un guardrail (BFF)", False, lambda: with_breaker("bedrock:ApplyGuardrail", guardrail)),
        # --- La CI : créer les rôles du projet, mais seulement sous la limite ---------------------------------
        ("CI : créer rag-dev-runtime AVEC la limite", True, lambda: deploy("iam:CreateRole", role("rag-dev-runtime"), iam__PermissionsBoundary=boundary_arn)),
        ("CI : créer rag-dev-runtime SANS la limite", False, lambda: deploy("iam:CreateRole", role("rag-dev-runtime"))),
        ("CI : créer rag-dev-bff AVEC la limite", True, lambda: deploy("iam:CreateRole", role("rag-dev-bff"), iam__PermissionsBoundary=boundary_arn)),
        ("CI : modifier le rôle du coupe-circuit", False, lambda: deploy("iam:PutRolePolicy", role("rag-account-budgets-action"), iam__PermissionsBoundary=boundary_arn)),
        ("CI : modifier son propre rôle", False, lambda: deploy("iam:PutRolePolicy", deploy_role)),
        ("CI : confier rag-dev-runtime à AgentCore", True, lambda: deploy("iam:PassRole", role("rag-dev-runtime"), iam__PassedToService="bedrock-agentcore.amazonaws.com")),
        ("CI : confier rag-dev-runtime à EC2", False, lambda: deploy("iam:PassRole", role("rag-dev-runtime"), iam__PassedToService="ec2.amazonaws.com")),
        ("CI : attacher AdministratorAccess à rag-dev-bff", False, lambda: deploy("iam:AttachRolePolicy", role("rag-dev-bff"), iam__PolicyARN="arn:aws:iam::aws:policy/AdministratorAccess", iam__PermissionsBoundary=boundary_arn)),
        ("CI : réécrire la confiance de rag-dev-runtime", False, lambda: deploy("iam:UpdateAssumeRolePolicy", role("rag-dev-runtime"))),
        ("CI : créer un rôle hors liste (rag-x-runtime)", False, lambda: deploy("iam:CreateRole", role("rag-x-runtime"), iam__PermissionsBoundary=boundary_arn)),
        ("CI : retirer la limite d'un rôle", False, lambda: deploy("iam:DeleteRolePermissionsBoundary", role("rag-dev-runtime"))),
        ("CI : détacher le coupe-circuit", False, lambda: deploy("iam:DetachRolePolicy", role("rag-dev-runtime"), iam__PolicyARN=f"arn:aws:iam::{account}:policy/rag-account-deny-bedrock")),
        ("CI : modifier le budget", False, lambda: deploy("budgets:ModifyBudget", f"arn:aws:budgets::{account}:budget/rag-account-monthly")),
        # --- Une pull request ne lit pas les conversations (traces, journaux de l'agent, mémoire) ------------
        ("PR : lire les traces de l'agent (flux spans)", False, lambda: plan("logs:GetLogEvents", f"{runtime_logs}:*")),
        ("PR : chercher dans les journaux de l'agent", False, lambda: plan("logs:FilterLogEvents", runtime_logs)),
        ("PR : chercher dans aws/spans", False, lambda: plan("logs:FilterLogEvents", spans_logs)),
        ("PR : requête Logs Insights sur aws/spans", False, lambda: plan("logs:StartQuery", spans_logs)),
        ("PR : lire la mémoire (ListEvents)", False, lambda: plan("bedrock-agentcore:ListEvents", memory)),
        ("PR : lire un événement de la mémoire", False, lambda: plan("bedrock-agentcore:GetEvent", memory)),
        ("PR : lire les traces X-Ray", False, lambda: plan("xray:BatchGetTraces", "*")),
        ("PR : lire un fichier de la piste CloudTrail", False, lambda: plan("s3:GetObject", f"arn:aws:s3:::rag-cloudtrail-{account}-{region}/AWSLogs/x.json.gz")),
        ("PR : décrire la mémoire (plan Terraform)", True, lambda: plan("bedrock-agentcore:GetMemory", memory)),
        ("PR : décrire les groupes de journaux (plan)", True, lambda: plan("logs:DescribeLogGroups", "*")),
    ]

    surprises = 0
    for title, expected, simulate in checks:
        decision = simulate()
        ok = (decision == "allowed") == expected
        surprises += not ok
        print(f"{'✅' if ok else '❌'} {title:<52} {decision:<13} (attendu : {'autorisé' if expected else 'refusé'})")
    print(f"\n{len(checks) - surprises}/{len(checks)} conformes")
    return 1 if surprises else 0


if __name__ == "__main__":
    sys.exit(main())
