# Architecture cible : Amazon Bedrock AgentCore (P8)

> Statut : **cible** (cadrage du 2026-10-22, [ADR-0070](../adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md)). L'architecture **en service** reste celle de [07-production-aws](07-production-aws.md) jusqu'à la bascule (P8.6).

## Vue d'ensemble

```mermaid
flowchart LR
    V["Visiteur<br/>(anonyme)"] --> CF["CloudFront + WAF<br/>forfait gratuit"]
    CF -->|"/ (page)"| S3["S3 privé<br/>(OAC)"]
    CF -->|"/api/* (OAC)"| BFF["Lambda BFF<br/>validation, limites"]
    BFF -->|"InvokeAgentRuntime<br/>(SigV4, rôle du BFF)"| RT["AgentCore Runtime<br/>agent LangGraph (ARM64)"]
    RT -->|"Converse (eu.)"| BR["Bedrock<br/>Claude Haiku 4.5"]
    RT <-->|"session (TTL ~1 h)"| MEM["AgentCore Memory<br/>(courte)"]
    RT -->|"MCP (SigV4,<br/>rôle du Runtime)"| GW["AgentCore Gateway"]
    GW --> POL{"Policy<br/>(Cedar)"}
    POL -->|"autorisé"| TL["Lambda d'outils<br/>search_constitution<br/>get_article"]
    TL --> SV["S3 Vectors"]
    TL -->|"embeddings"| BR
    RT -. "traces OTEL (ADOT)" .-> OBS["AgentCore Observability<br/>(CloudWatch)"]
    OBS --> EV["AgentCore Evaluations<br/>(lots, en CI)"]
```

## Qui appelle qui, avec quelle identité

| Appel | Authentification | Ce qui l'interdit à un autre |
|---|---|---|
| Visiteur → CloudFront | aucune (démo publique) | WAF : réputation IP, limite par IP, règles gérées |
| CloudFront → BFF | OAC (SigV4 de la distribution) | Function URL `AWS_IAM`, autorisation limitée à CETTE distribution |
| BFF → Runtime | SigV4, rôle du BFF | politique de ressource du Runtime : ce rôle seulement |
| Runtime → Gateway | SigV4, rôle du Runtime (AgentCore Identity) | autorisation entrante de la Gateway : ce rôle seulement |
| Gateway → outils | Policy (Cedar), puis rôle de service de la Gateway | `permit` limité à 2 outils et à des paramètres valides ; *confused deputy* |
| Runtime, outils → Bedrock | rôles d'exécution | profils `eu.` seulement ; coupe-circuit budgétaire (refus de Bedrock) |

## Ce qui ne change pas

Couches Terraform à états séparés et contrats SSM (ADR-0027), identité des couches vérifiée (ADR-0062), modules de couche (ADR-0063), CI sans clé (OIDC, limite de permissions, ADR-0060), coupe-circuit de compte (ADR-0061), GitOps et promotion en prod (ADR-0058, ADR-0067), destruction et reconstruction (ADR-0068, ADR-0069).

## Hors du chemin public

Ateliers isolés : **Harness** (le même agent en configuration), **Browser** (vérification de la version de la Constitution sur Légifrance), **Code Interpreter** (statistiques sur le corpus). L'agent de la démo n'y a pas accès.
