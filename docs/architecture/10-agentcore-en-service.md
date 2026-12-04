# Architecture en service : Amazon Bedrock AgentCore (dev et prod)

> Statut : **en service** depuis le 2026-12-01 (dev et prod). Elle remplace la [cible AgentCore](09-agentcore-cible.md) (cadrage d'octobre) et la [première production](07-production-aws.md) (Lambda d'agent, retirée par ADR-0089).

## Vue d'ensemble

```mermaid
flowchart LR
    V["Visiteur<br/>(anonyme)"] --> CF["CloudFront + WAF<br/>limite par IP, règles gérées"]
    CF -->|"/ (page)"| S3["S3 privé (OAC)<br/>web/"]
    CF -->|"/api/* (OAC, SigV4)"| BFF["Lambda BFF<br/>validation, limites"]
    BFF -->|"ApplyGuardrail<br/>(la question seule)"| GR["Bedrock Guardrails<br/>PROMPT_ATTACK, STANDARD<br/>mode détection"]
    BFF -->|"InvokeAgentRuntime<br/>endpoint live"| RT["AgentCore Runtime<br/>agent LangGraph (ARM64)"]
    RT -->|"Converse"| LLM["Claude Haiku 4.5<br/>profil d'application étiqueté"]
    RT <-->|"5 derniers échanges, 1 h"| MEM["AgentCore Memory"]
    RT -->|"MCP, SigV4"| GW["AgentCore Gateway"]
    GW --> CED{"Cedar<br/>ENFORCE"}
    CED -->|"autorisé"| TL["Lambda d'outils<br/>search_constitution<br/>get_article"]
    TL --> SV["S3 Vectors<br/>146 extraits enrichis"]
    TL -->|"embedding de la question"| EMB["Cohere Embed v4<br/>profil d'application étiqueté"]
    RT -. "traces OTEL (ADOT)" .-> OBS["CloudWatch<br/>traces, journaux, alarmes"]
```

## Le trajet d'une question

1. **CloudFront** sert la page et transmet `/api/ask` au BFF. La requête est signée par OAC, et la Function URL refuse tout appel non signé (403). Le **WAF** bloque les rafales venant d'une même IP (403).
2. **Le BFF** valide le corps (4 Kio au plus), puis soumet **la question seule** au filtre d'attaques de prompt. En mode détection, il journalise le verdict et la question passe (ADR-0096).
3. **Le Runtime** démarre une microVM pour la session, ou réutilise celle qui est encore chaude (inactivité : 300 s). L'agent relit les 5 derniers échanges de la session dans Memory.
4. **Le premier appel d'outil est imposé par le graphe** : `get_article` si la question cite un article, `search_constitution` sinon. L'appel passe par la Gateway, où **Cedar** n'autorise que ces deux outils, avec des paramètres valides.
5. **La recherche** compare la question aux vecteurs de « contexte + extrait » (ADR-0101) et renvoie le **texte exact** des 4 meilleurs extraits.
6. **Haiku répond à partir des extraits seulement**, en citant les pages. S'il n'y a rien d'utile, il donne le refus exact (« Je ne sais pas : cette information n'est pas dans la Constitution. »).
7. Le Runtime répond toujours **200, avec une enveloppe** `{status, …}`. Le BFF la traduit en 200, 400, 503 (avec `Retry-After`) ou 500 (ADR-0081, ADR-0064). La page affiche la réponse **comme du texte**, jamais comme du HTML.

## Qui appelle qui, avec quelle identité

| Saut | Authentification | Ce qui l'interdit à un autre |
|---|---|---|
| Visiteur → CloudFront | aucune (démo publique) | WAF : limite par IP, réputation, règles gérées |
| CloudFront → BFF | OAC (SigV4 de la distribution) | Function URL `AWS_IAM` ; autorisation donnée à cette distribution seulement |
| BFF → Runtime | SigV4, rôle `rag-<env>-bff` | politique de ressource du Runtime : le BFF seulement ; en **dev**, aussi le rôle de déploiement de la CI, pour évaluer le candidat (ADR-0098) |
| Runtime → Gateway | SigV4, rôle `rag-<env>-runtime` | politique de ressource de la Gateway, puis Cedar en ENFORCE |
| Gateway → outils | rôle de service de la Gateway | `lambda:InvokeFunction` sur la Lambda d'outils de l'environnement seulement |
| Runtime, outils → Bedrock | rôles d'exécution | limite de permissions : seuls les rôles protégés par le coupe-circuit peuvent appeler un modèle |
| BFF → Guardrails | rôle du BFF | son guardrail et son profil inter-régions seulement |

## Les garde-fous, couche par couche

| Couche | Garde-fou | Référence |
|---|---|---|
| Réseau | WAF (403), CloudFront, Function URL signée | ADR-0026, ADR-0083 |
| Débit | exécutions réservées : BFF 1 en dev, 2 en prod ; au-delà, 429 et nouvel essai automatique de la page | ADR-0043, ADR-0099 |
| Entrée | taille du corps, longueur de la question, filtre d'attaques en détection | ADR-0096 |
| Agent | prompt système, premier outil imposé, refus exact, aucune appréciation, ni code ni lien | ADR-0033, ADR-0096 |
| Outils | Cedar en ENFORCE (2 outils, numéros d'article valides) | ADR-0076 |
| Sortie | réponse affichée comme du texte (pas de XSS) | ADR-0049 |
| Coût | budget du compte à 20 $ : au-delà, coupe-circuit sur Bedrock, le Runtime et le filtre (503 « en pause ») | ADR-0054, ADR-0093, ADR-0100 |
| IAM | limite de permissions, simulateur (36 contrôles) | ADR-0060, ADR-0087 |
| Données | aucun contenu dans les journaux ; traces masquées en prod ; CloudTrail hors du chemin normal | ADR-0052, ADR-0085, ADR-0087 |

## Dev et prod

| | Dev | Prod |
|---|---|---|
| Adresse | <https://d25vdd63fn4v7i.cloudfront.net> | <https://d3bftw4ar2ufdc.cloudfront.net> |
| Déploiement | automatique à chaque fusion dans `develop`, candidat évalué avant la bascule (`deploy-dev`) | manuel depuis `main` (`deploy-prod`) : image servie en dev, AgentCore Evaluations, contrôle, retour arrière |
| Contenu des traces | gardé 7 jours (pour comprendre et évaluer) | masqué (`REDACTED`), 14 jours |
| Questions simultanées | 1 (BFF), outils 2 | 2 (BFF), outils 4 |
| Filtre d'attaques | CLASSIC et STANDARD (mesure), STANDARD appliqué | STANDARD |
| Appelants du Runtime | BFF, rôle CI | BFF seulement |
| Rôle testeur de la Gateway | oui | non |

`account` (budget, coupe-circuit, CloudTrail, anomalies de coût) et `shared` (registre d'images, rôles de la CI, limite de permissions) sont communs aux deux environnements, et appliqués à la main (ADR-0097).

## Coûts (constatés)

- **Par question** : environ 0,002 à 0,004 $ (Haiku, Runtime, embedding, filtre à 0,00015 $).
- **Au repos** : quasi nul. Tout est facturé à l'usage, et la mémoire du Runtime ne compte que pendant les 300 s d'inactivité d'une session.
- **Par release prod** : environ 0,30 $ (AgentCore Evaluations, plus 50 questions de contrôle).
- **Le 1ᵉʳ décembre 2026**, journée exceptionnelle (premier déploiement de la prod, red team, 4 AgentCore Evaluations, centaines de questions de test) : **8,88 $** au total, dont Haiku 3,74 $, AgentCore 3,10 $ (juges compris), TVA 1,81 $, reranker 0,19 $ (banc E2). Le 2 décembre : 0,47 $.

## Couches Terraform

```text
bootstrap ─► account ─► shared ─► envs/<env>/ data ─► tools ─► gateway ─► agent ─► bff ─► edge ─► observability
 (état)    (budget,    (ECR, CI,          (S3      (Lambda    (Gateway,   (Runtime,  (BFF,   (CloudFront,  (alarmes,
            CloudTrail) limite)            Vectors)  d'outils)  Cedar)      Memory)    filtre) WAF, page)    tableau)
```

Chaque couche a son propre état, et les couches échangent par **contrats SSM** `/rag/<env>/<couche>/*` (ADR-0027, ADR-0063). Pour appliquer une couche : `scripts/apply-layer.sh envs/<env>/<couche>` ([guide d'exploitation](../exploitation.md)).
