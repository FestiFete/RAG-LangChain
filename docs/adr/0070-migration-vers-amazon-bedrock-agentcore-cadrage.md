# ADR-0070 — Migration vers Amazon Bedrock AgentCore : cadrage

| Statut | Date | Phase |
|---|---|---|
| Accepté (remplace en partie ADR-0024 ; précise ADR-0055) | 2026-10-22 | Migration AgentCore (P8.0) |

## Contexte

L'agent (LangGraph, 2 outils) tourne dans une Lambda conteneur ARM64, derrière CloudFront, OAC et WAF (ADR-0024), et ses traces partent vers LangFuse (ADR-0055). Objectif : migrer vers **Amazon Bedrock AgentCore**, en n'utilisant ses services que **lorsqu'ils servent l'application**, avec la sécurité et la FinOps comme critères.

Constats du cadrage (documentation AWS et fournisseur Terraform, 2026-10-22) :

- **Paris (eu-west-3)** : Runtime (microVM), Harness, Memory, Gateway, Identity, Policy, Observability, Evaluations, Browser et Code Interpreter sont disponibles. Ne le sont pas : Runtime Instances, Registry, Web Search, dont on n'a pas besoin.
- **Terraform** : le fournisseur `hashicorp/aws` 6.69.1 gère 21 ressources `aws_bedrockagentcore_*` (runtime, endpoints, gateway, targets, policy engine, policies, memory, evaluators, online evaluation, harness, workload identity…).
- **Accès du compte** : le plan de contrôle AgentCore répond (`list-agent-runtimes`, `list-memories`, `list-gateways`). **Bedrock reste suspendu** (« Error 002 ») : aucun agent ne peut répondre tant qu'AWS ne lève pas la suspension.
- **Authentification entrante** : Runtime et Harness n'acceptent que **SigV4 ou JWT** ; CloudFront (OAC) ne sait pas signer vers AgentCore. C'est la raison qui avait fait écarter AgentCore dans l'ADR-0024.
- **Tarifs** (à l'usage, sans minimum) :
  - Runtime microVM v2 : 0,1276 $ par vCPU-heure (CPU non facturé pendant l'attente des E/S) et 0,0169 $ par Go-heure ;
  - Gateway : 0,005 $ pour 1 000 appels ;
  - Policy : 0,000025 $ par autorisation ;
  - Identity : gratuit via Runtime ou Gateway ;
  - Memory courte : 1 $ par Go ingéré, 0,10 $ par Go-mois ;
  - Evaluations intégrées : 0,0024 $ pour 1 000 tokens en entrée et 0,012 $ pour 1 000 en sortie, avec 25 % de réduction en lots ;
  - Observability : tarifs CloudWatch.

## Décision

| Sujet | Choix |
|---|---|
| **Agent** | **AgentCore Runtime** (protocole HTTP : `/invocations`, `/ping`, port 8080, ARM64). Le graphe LangGraph migre presque tel quel : 1ᵉʳ outil imposé, règle de refus, tests. **Atelier Harness** en parallèle : le même agent déclaré en configuration, comparé sur le même jeu d'évaluation |
| **Outils** | `search_constitution` et `get_article` sortent de l'agent : une Lambda exposée en outils **MCP** par **AgentCore Gateway** |
| **Contrôle des outils** | **Policy** (Cedar) sur la Gateway : seuls nos deux outils, avec des paramètres valides ; tout le reste est refusé |
| **Identités** | **Identity** : la Gateway n'accepte que le rôle du Runtime (SigV4) ; le Runtime n'accepte que le rôle du BFF |
| **Accès public anonyme** | **BFF mince** : une Lambda derrière CloudFront, OAC, WAF et le forfait gratuit, qui valide la requête et appelle `InvokeAgentRuntime` en SigV4 avec son propre rôle. La défense en profondeur actuelle est conservée (WAF, concurrence réservée, coupe-circuit) |
| **Mémoire** | **Memory courte seulement**, TTL d'environ 1 h (précisé par ADR-0084 : AWS garde 7 jours au minimum ; l'agent relit 1 h ; effaçable à la demande), pour les questions de suivi. Identifiant de session aléatoire côté navigateur, avertissement explicite sur la page. **Pas de mémoire longue** (pas d'identité de visiteur) |
| **Observabilité** | **AgentCore Observability** (ADOT → CloudWatch) ; **LangFuse retiré de la production**, mais gardé dans le laboratoire (V4, local) |
| **Confidentialité et évaluation** | **dev et CI** : contenu visible dans les traces, mais ce sont nos questions de test → **évaluation par lots** à chaque déploiement, en plus du garde-fou déterministe. **prod** : contenu des visiteurs **masqué**, conservation courte, **pas d'évaluation en ligne** sur le trafic réel |
| **Browser, Code Interpreter** | **Pas dans le chemin public** : rien à apporter à un RAG sur un texte fixe, et une surface d'attaque en plus. **Atelier isolé** seulement |
| **Sécurité et FinOps, avec les agents « frontier » d'AWS** | **AWS Security Agent** : test d'intrusion de la démo publique (eu-west-1, essai de 2 mois). **AWS FinOps Agent** : analyse des coûts (préversion gratuite, us-east-1, données de toutes les régions). En plus : coupe-circuit étendu au rôle du Runtime, étiquettes de coût, détection d'anomalies |
| **Ordre** | Ce qui se teste **sans modèle** d'abord : outils (`get_article` par clé déterministe, sans embedding), Gateway, Policy, BFF ; ensuite, ce qui exige Bedrock |

## Options écartées

| Option | Raison |
|---|---|
| Harness seul (abandon de LangGraph) | Perte du 1ᵉʳ outil imposé et d'une partie des tests ; gardé en atelier de comparaison |
| Cognito et JWT depuis le navigateur | La démo ne serait plus anonyme, et le WAF ne protégerait plus l'agent |
| Runtime en mode PUBLIC appelé sans intermédiaire | Pas d'authentification possible pour un visiteur anonyme ; coût non borné |
| Runtime en mode VPC | Passerelle NAT à ~32 $/mois, hors budget ; le Runtime n'appelle que des services AWS publics, et son entrée reste SigV4 |
| Garder LangFuse à côté d'AgentCore Observability | Deux systèmes de traces ; Evaluations ne lit que CloudWatch |
| Mémoire longue | Exige une identité de visiteur, incompatible avec une démo anonyme |
| Évaluation en ligne en prod | Elle a besoin du contenu des visiteurs, que l'on masque |

## Conséquences

- + Chaque brique AgentCore utilisée a une raison d'être dans l'application ; Browser et Code Interpreter sont appris en atelier, sans exposition
- + Les outils deviennent réutilisables (MCP) et contrôlés de façon déterministe (Policy), indépendamment du modèle
- + Évaluation de la qualité par juge LLM (fidélité, choix d'outil) en plus du garde-fou à mots-clés
- - Un saut de réseau de plus par question (BFF → Runtime → Gateway → Lambda d'outils) : latence à mesurer
- - La promesse de la page change : « conservé environ 1 h, pour le fil de la conversation » (devenue, ADR-0084 : « relue sur une heure, conservée 7 jours au plus, effaçable »)
- - **Tant que Bedrock est suspendu**, l'agent, la mémoire et les évaluations ne peuvent pas être vérifiés de bout en bout
- - Coût AgentCore estimé à quelques centimes par mois pour la démo ; une évaluation par lots (14 questions × 3 évaluateurs) coûte environ 0,35 à 0,45 $ par passage : à réserver aux releases, pas à chaque commit

## Références

- docs/roadmap-agentcore.md ; docs/architecture/09-agentcore-cible.md ; APPRENTISSAGE.md §61
- [Régions AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html) ; [tarifs AgentCore](https://aws.amazon.com/bedrock/agentcore/pricing/) ; [Policy (Cedar)](https://aws.amazon.com/blogs/security/why-policy-in-amazon-bedrock-agentcore-chose-cedar-for-securing-agentic-workflows/) ; [AWS FinOps Agent](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-finops-agent-preview/) ; [AWS Security Agent](https://aws.amazon.com/about-aws/whats-new/2026/03/aws-security-agent-ondemand-penetration/)
