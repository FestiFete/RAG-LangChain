# Feuille de route : migration vers Amazon Bedrock AgentCore (P8)

Décisions de cadrage : [ADR-0070](adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md). Architecture cible : [09-agentcore-cible](architecture/09-agentcore-cible.md).

Méthode inchangée : **une brique à la fois**, exécutée et observée, documentée dans `APPRENTISSAGE.md`, une PR par brique. Chaque brique dit ce qu'elle apprend, ce qu'elle coûte, et ce qui la protège.

Contrainte : **Bedrock est suspendu**. Les briques marquées 🧱 se testent sans modèle ; celles marquées 🔒 attendent le rétablissement pour leur vérification de bout en bout. Elles peuvent être construites avant.

| Phase | Statut |
|---|---|
| P8.0 Cadrage | ✅ (ADR-0070) |
| P8.1 à P8.4 Outils, Gateway, Identity, Policy | ✅ (ADR-0072, ADR-0074, ADR-0075, ADR-0076, ADR-0077) |
| P8.5 à P8.7 Agent sur Runtime, BFF, Memory | ✅ (ADR-0078 à ADR-0084) ; retrait de l'ancienne Lambda reporté à P8.14 |
| P8.8 Observability | ✅ (ADR-0085) ; retrait de LangFuse reporté à P8.14 |
| P8.9 Evaluations | ✅ construit et vérifié sur l'agent local (ADR-0086) ; 🔒 mesure de l'agent déployé et CI (P8.14) |
| P8.10 Sécurité | ✅ IAM, CI, accès aux conversations, piste CloudTrail (ADR-0087) ; ré-audit du 2026-10-23 (`docs/audit/2026-10-23/`, 76/100) ; test d'intrusion reporté au retour de Bedrock |
| P8.11 FinOps | À faire |
| P8.12 à P8.13 Ateliers Harness, Browser et Code Interpreter | À faire |
| P8.14 Prod et documentation | À faire |

---

## Les outils, hors de l'agent

### P8.1 🧱 Une Lambda d'outils
- `search_constitution(question)` (embedding puis S3 Vectors 🔒) et `get_article(numero)`, qui lit **par clé déterministe** (`GetVectors`) : **sans Bedrock**, ce qui corrige aussi REL-F1.
- Rôle au moindre privilège (index en lecture seule), limite de permissions, tests.
- **Concept** : séparer le raisonnement (l'agent) de l'action (les outils).
- **Fait** (ADR-0072) : `src/rag_tools/`, couche `tools`, `scripts/call_tool.py`. Le coupe-circuit ne couvre pas encore le rôle `rag-*-tools` (P8.11).

### P8.2 🧱 AgentCore Gateway
- Gateway MCP, cible Lambda (schéma des 2 outils), `tools/list` puis `tools/call get_article`.
- **Concept** : MCP, un outil décrit une fois et utilisable par n'importe quel agent.
- **Coût** : 0,005 $ pour 1 000 appels.
- **Fait** (ADR-0074) : module `agentcore-gateway`, couche `gateway` (entrée SigV4, sortie par le rôle de la Gateway), description des outils dans `src/rag_tools/tool_schemas.json`, `scripts/call_gateway.py`.

### P8.3 🧱 AgentCore Identity
- Entrée de la Gateway : **SigV4**, avec seulement le rôle du futur Runtime ; sortie vers la Lambda : rôle de service, avec protection contre le *confused deputy*.
- **Concept** : les trois couches d'authentification (entrante, sortante, vers l'amont) et leurs erreurs 401 et 403 qui se ressemblent.
- **Fait** (ADR-0075) : politique de ressource sur la Gateway (`Deny` hors de `aws:PrincipalArn` = `rag-<env>-runtime`, nom réservé pour P8.5), rôle `rag-dev-gateway-tester` (dev seulement), `call_gateway.py --as tester|anonymous`. Constaté : admin 403, sans signature 401, testeur ✅.

### P8.4 🧱 Policy (Cedar)
- Moteur de politiques attaché à la Gateway : `permit` pour nos 2 outils, `get_article` avec un numéro valide (`89`, `34-1`…), et refus par défaut.
- Rédaction en langage naturel, traduite en Cedar et vérifiée par analyse automatique, puis comparée à une politique écrite à la main.
- **Contre-épreuve** : un appel hors politique est refusé, et le refus est journalisé.
- **Coût** : 0,000025 $ par autorisation ; la rédaction en langage naturel est facturée 0,13 $ pour 1 000 tokens, une seule fois.
- **Fait** (ADR-0076) : moteur `rag_<env>_gateway` en `ENFORCE`, une politique par outil (`infra/layers/gateway/policies/`), `get_article` limité aux 108 articles de l'index (`scripts/list_articles.py` : Cedar n'a pas d'expressions régulières). Constaté : `LOG_ONLY` mesure sans bloquer ; refus Cedar = HTTP 200 + JSON-RPC `-32002`.
- **Fait** (ADR-0077) : rédaction en langage naturel (`scripts/generate_policy.py`) comparée aux politiques écrites à la main : actions, ressource et liste d'articles justes, mais identités fausses (`IamEntity::"rag-dev-runtime"` au lieu de l'ARN STS), testeur perdu, et une proposition sans constat qui annulerait la liste. Brouillon seulement ; `ALLOW_ALL` bien repéré.

## L'agent et son accès public

### P8.5 🧱🔒 L'agent sur AgentCore Runtime
- Conteneur ARM64 au contrat HTTP (`/invocations`, `/ping`, port 8080) : le graphe LangGraph appelle les outils par la Gateway (client MCP signé).
- Rôle d'exécution : profils Bedrock `eu.` seulement, Gateway seulement, *confused deputy*, limite de permissions.
- Versions et endpoints du Runtime : retour arrière par endpoint, comme l'alias `live` (ADR-0065).
- Modules Terraform `agent-runtime` et `tool-gateway`, nouvelles couches `layers/agent` et `layers/tools`.
- 🔒 réponses réelles.
- Découpage, Bedrock étant suspendu : **P8.5a** outils découverts dans la Gateway (agent local, Ollama) ; **P8.5b** contrat HTTP du Runtime (SDK `bedrock-agentcore`, conteneur ARM64 local) ; **P8.5c** Terraform (dépôt, rôle `rag-<env>-runtime`, Runtime, endpoint `live`) ; **P8.5d** 🔒 réponses réelles.
- **Fait P8.5a** (ADR-0078) : `rag_app/gateway.py` (client MCP maison), `RAG_TOOLS_SOURCE=gateway`. Constaté avec Qwen3 en local : l'agent se corrige après un refus Cedar (`49-3` puis `49`) ; une panne d'outil fait un 503 au lieu d'un faux « je ne sais pas ».
- **Fait P8.5b** (ADR-0079) : `rag_app/runtime.py` (SDK `bedrock-agentcore`, groupe `runtime`), cœur commun `handler.answer`, `Dockerfile.runtime` (ARM64, non root). Constaté : `request_id` du Runtime suivi jusqu'aux journaux ; conteneur prêt en 1 s ; Bedrock suspendu → 503 `paused`.
- **Fait P8.5c** (ADR-0080) : dépôt `rag-agent`, module `agent-runtime`, couche `agent`, endpoint `live`. Constaté : le rôle `rag-dev-runtime` passe la Gateway (IAM et Cedar) sans retouche ; MMDSv2 d'office ; le 503 du conteneur devient un **424** (corps perdu, à traiter en P8.6) ; journaux sans conservation (P8.8).

### P8.6 🧱 Le BFF, et la bascule
- La Lambda mince derrière CloudFront, OAC, WAF et le forfait gratuit : validation, `InvokeAgentRuntime` (SigV4), conversion du flux en JSON `{answer, sources}`, codes 400, 503 et 500 conservés (ADR-0064).
- La politique de ressource du Runtime n'accepte que le rôle du BFF.
- L'ancienne Lambda d'agent disparaît ; la page ne change pas, sauf l'identifiant de session.
- **Contre-épreuve** : appel direct au Runtime sans signature (403), par un autre rôle (403).
- Découpage : **P8.6a** enveloppe des réponses du Runtime ; **P8.6b** le BFF et la politique de ressource du Runtime ; **P8.6c** la bascule (CloudFront, page, retrait de l'ancienne Lambda, CI).
- **Fait P8.6a** (ADR-0081) : le Runtime répond toujours 200, `{status, error, retry_after}` ; constaté : 503 et 400 arrivent entiers (version 2, `live` suit).
- **Fait P8.6b** (ADR-0082) : BFF `rag-dev-bff` (zip, alias `live`, Function URL `AWS_IAM`), contrat `/rag/dev/bff/*` de même forme que `api`, Runtime fermé à tout autre rôle. Constaté : 503 + Retry-After par le BFF ; 400 en 0,2 s sans réveiller le Runtime ; administrateur en direct → 403 ; BFF à froid en 0,3 s.
- **Fait P8.6c** (ADR-0083) : `api_component = "bff"` (edge, observability), page avec `x-session-id`. Dev avait été descendu : façade et alarmes créées directement devant le BFF. Constaté : page 200, `/api/health` 200, `/api/ask` 503 + Retry-After à travers CloudFront. **Reste** : retirer l'ancienne Lambda du code (couche `app`, image `rag-api`, CI) : **reporté à P8.14** (décision du 2026-10-23), avec la migration de la prod et la réécriture de la CI ; `DEV_DEPLOY_ENABLED` reste à `false` d'ici là.

### P8.7 🔒 Memory courte
- Mémoire de session, TTL d'environ 1 h ; identifiant de session aléatoire (`sessionStorage`) ; avertissement sur la page ; bouton « nouvelle conversation ».
- **Concept** : mémoire courte (événements) et mémoire longue (extraits), et pourquoi on n'utilise pas la seconde.
- **Coût** : 1 $ par Go ingéré (12 Ko minimum par événement), soit quelques centimes.
- **Fait** (ADR-0084) : Memory `rag_<env>_memory` (7 jours, minimum du service : un « TTL 1 h » est impossible), l'agent relit la dernière heure (5 échanges), `POST /api/forget` et « Nouvelle conversation », notice corrigée. Constaté : une question de suivi s'appuie sur l'échange précédent ; effacement par la page publique.

## Observer et évaluer

### P8.8 🧱🔒 AgentCore Observability
- ADOT dans l'image, CloudWatch Transaction Search activé, tableau de bord GenAI Observability.
- **Masquage du contenu des visiteurs en prod**, contenu visible en dev et en CI (questions de test).
- Retrait de LangFuse de la production (dépendance, `tracing.py`, clés SSM, droit IAM) ; le laboratoire le garde. **Reporté à P8.14**, avec l'ancienne Lambda : LangFuse est dans un groupe uv à part, incompatible avec ADOT.
- **Fait** (ADR-0085) : Transaction Search (couche `account`, avec le coupe-circuit qui couvre maintenant le Runtime et les outils), ADOT dans l'image, BFF en traçage actif (sans lui, `Sampled=0` : aucune trace), contenu masqué hors dev (vérifié), conservation des journaux du Runtime (14 jours), refus et tokens lus dans les journaux du Runtime. Reste : traces de la Gateway (livraison vers X-Ray) et de la Lambda d'outils ; métriques de refus et de tokens à observer quand Bedrock reviendra.

### P8.9 🔒 AgentCore Evaluations
- Évaluateurs intégrés (`Faithfulness`, `ToolSelectionAccuracy`, `Correctness`), plus un évaluateur sur mesure : refus attendu hors sujet.
- **Évaluation par lots** en CI sur les 14 questions, à côté du garde-fou déterministe ; seuils.
- **Pas d'évaluation en ligne en prod** (contenu masqué).
- **Coût** : environ 0,35 $ par passage (en lots), réservé aux releases.
- **Fait** (ADR-0086) : `scripts/evaluate_agentcore.py` (local ou dev, `--gate`), `Evaluate` à la demande avec TrajectoryInOrderMatch, Correctness, Faithfulness ; refus vérifié par `is_refusal` (`Builtin.Refusal` mesure l'esquive : constaté 0 sur nos refus) ; réponses de référence dans `eval_questions.json`. Les juges fonctionnent **sans** Bedrock du compte : vérifié sur l'agent local (Ollama), 14 questions, 0,26 $. **Reste** 🔒 : mesurer l'agent déployé sur Bedrock, recalibrer les seuils, brancher la CI (P8.14).

## Sécurité et FinOps

### P8.10 🧱 Sécurité
- Limite de permissions et rôles de la CI étendus aux nouveaux rôles (`rag-*-agent`, `rag-*-tools`, `rag-*-bff`), simulation IAM.
- CloudTrail, conservation et accès aux journaux du Runtime (qui contiennent des payloads).
- **AWS Security Agent** : test d'intrusion de la démo publique (essai gratuit), puis correction des constats.
- Ré-audit `audit-waf`, en différentiel avec le 2026-10-21.
- **Fait** (ADR-0087) : `bedrock:InvokeModel` réservé par la limite aux rôles `api`, `runtime`, `tools` (protégés par le coupe-circuit) ; la CI gère les rôles d'AgentCore ; le rôle de plan ne lit plus les conversations (journaux, `aws/spans`, mémoire, traces, piste) ; piste CloudTrail `rag-account` (données d'AgentCore hors chemin normal : les corps des requêtes portent la question) ; `scripts/simulate_iam.py` 28/28. **Reportés** : test d'intrusion (retour de Bedrock, procédure dans ADR-0087).
- **Ré-audit** (`docs/audit/2026-10-23/`) : 76/100, maturité 4, aucun Critical ; un High (TF-F10, clés LangFuse dans l'état de la couche account) corrigé (PR #41). Feuille de route : gains rapides (scripts de cycle de vie, plafond des outils, traces de dev, motif de la limite, documentation), puis P8.11 (sessions du Runtime) et P8.14 (livraison du chemin servi).

### P8.11 🧱 FinOps
- Coupe-circuit étendu (refus de Bedrock sur les rôles du Runtime et des outils `rag-*-tools`) : **fait en P8.8** (ADR-0085, rôles lus dans les contrats existants). CI autorisée à gérer `rag-*-tools` et `rag-*-gateway`, étiquettes de répartition, détection d'anomalies de coûts (COST-F6).
- **AWS FinOps Agent** : rapport de coûts du compte, opportunités, enquête sur une anomalie.
- Coût par question mesuré, comparé à celui de la Lambda (ADR-0048).

## Ateliers (hors chemin public)

### P8.12 🔒 Atelier Harness
- Le même agent **déclaré en configuration** (modèle, prompt, outils Gateway, limites), comparé au Runtime : qualité (même évaluation), latence, coût, ce qu'on gagne et ce qu'on perd sans code.

### P8.13 🧱🔒 Atelier Browser et Code Interpreter
- **Browser** : un travail ponctuel qui vérifie sur Légifrance si la Constitution a été modifiée depuis notre version (8 mars 2024).
- **Code Interpreter** : statistiques sur le corpus (articles, longueurs), calculées dans un bac à sable.
- Aucun accès depuis la démo publique.

## P8.14 Prod et documentation
- Promotion en prod (`deploy-prod`, ADR-0067), runbook mis à jour, coûts constatés, limites.
- Retrait de l'ancienne Lambda (couche `app`, module `rag-api`, CI) et de **LangFuse** (groupe uv `langfuse`, `tracing.py`, clés SSM, droit IAM ; ADR-0085), réglages de traces de prod (`trace_content = false`).

**Critère de fin** : la démo publique répond par AgentCore (Runtime, Gateway, Policy, Memory courte), observée et évaluée, pour un coût mesuré, comparable à l'architecture Lambda.
