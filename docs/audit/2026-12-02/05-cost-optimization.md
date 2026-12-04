# Optimisation des coûts (05) — Audit

**Score :** 91/100  **Maturité :** 5 (Optimized)  **Couverture :** 95 %  **Confiance :** high
**Applicable :** oui

**Score précédent (2026-10-23) :** 87/100 → **actuel :** 91/100

## Charte et périmètre

Capacité à fournir le résultat attendu au coût le plus bas : éviter le gaspillage, dimensionner au plus juste, choisir le bon modèle de tarification, rendre les coûts visibles et attribuables, maîtriser la dépense dans le temps. Ancrage : pilier *Cost Optimization* du AWS Well-Architected Framework (COST01 gestion financière, dont [COST01-BP03 budgets et prévisions](https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/cost_cloud_financial_management_budget_forecast.html), consulté par le serveur MCP de documentation AWS : « AWS Budgets … filters such as service, AWS Region, and tags » ; COST03 attribution, [COST03-BP02](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/cost_monitor_usage_org_information.html) ; COST06 dimensionnement), complété par les pages que le dépôt cite lui-même (tarifs AgentCore, [actions de budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html), [profils d'inférence d'application](https://docs.aws.amazon.com/bedrock/latest/userguide/cost-mgmt-application-inference-profiles.html)).

Ne couvre PAS : le réglage fin des performances (→ Efficacité des performances, 04 ; seul l'arbitrage prix/performance est traité ici), la justesse de la mise à l'échelle (→ Scalabilité, 11), la résistance aux abus en tant que contrôle de sécurité (→ Sécurité, 02 ; ici seul l'effet sur la facture est noté).

Périmètre audité (worktree `docs/e3-documentation`, commit `3e78d33d5f74`) : couche `account` (budget, coupe-circuit, étiquettes de répartition, moniteur d'anomalies, Transaction Search, piste CloudTrail), modules `budget-guard`, `observability`, `agent-runtime`, `container-registry`, couche `edge`, `tfvars` des BFF et outils (dev, prod), `scripts/env.sh`, `src/rag_app/contexts.py`, `scripts/evaluate_agentcore.py`, ADR-0054, 0061, 0090, 0093, 0094, 0095, 0100, 0101, `docs/architecture/10-agentcore-en-service.md`, `docs/exploitation.md`. Pack de contexte : `docs/audit/2026-12-02/contexte/` (inventaire, `aws/budgets.json`, `aws/couts-decembre.json`, `aws/journaux.json`, `aws/alarmes.json`, `aws/lambda-concurrence.txt`, `aws/profils-application.json`).

Mode : **statique + AWS en lecture seule** (`AWS_PROFILE=rag-dev`, eu-west-3 ; Budgets et Cost Explorer en us-east-1). Appels faits par l'auditeur : `budgets describe-budget`, `budgets describe-budget-actions-for-budget`, `ce get-anomaly-monitors`, `ce get-anomaly-subscriptions`, `ce list-cost-allocation-tags`, et **deux** requêtes `ce get-cost-and-usage` (0,02 $ au total) : par service (novembre et décembre), puis par étiquette `Environment` et service (décembre).

Contexte : démo publique pédagogique, un compte, une région, budget de 20 $/mois, un seul mainteneur ; reconstruction A → E terminée, **dev et prod en service sur AgentCore** depuis le 2026-12-01 ; ancienne Lambda et LangFuse retirés (ADR-0089).

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| COST-F1 | Medium | Coût dominant (Bedrock) non attribuable par environnement ; attribution par étiquettes non activée ni codifiée | **Corrigé** | Étiquettes `Project`, `Environment`, `Component` activées par Terraform : `infra/account/main.tf:117-122`, `infra/account/variables.tf:42-46` ; confirmé en direct (`ce list-cost-allocation-tags --status Active` : 3 étiquettes, actives depuis le 2026-11-30). Profils d'inférence d'application par usage et par environnement : `docs/adr/0094-profils-d-inference-d-application-etiquetes.md:15-19` ; 4 profils `rag-{dev,prod}-{llm,embedding}` ACTIVE (`contexte/aws/profils-application.json`). Attribution vérifiée dans la facture : décembre, Haiku 3,19 $ en dev et 0,40 $ en prod (`ce get-cost-and-usage` groupé par `Environment`). Résidus traités à part : COST-F9 (budget unique), COST-F10 (dépense hors étiquette) |
| COST-F2 | Medium | Fenêtre de dépassement du coupe-circuit : le budget de 20 $ n'est pas un plafond strict | **Toujours ouvert** (preuve renforcée) | Les alarmes de coût et de sessions ne font que notifier : `infra/modules/observability/main.tf:85-87`, `infra/modules/observability/main.tf:233-241`, `infra/modules/observability/main.tf:420-436`. Délai mesuré : aucune dépense visible pendant 7 h, 2,20 $ affichés à 18:00 le 2026-12-01 (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:13-15`) alors que la journée a coûté **8,88 $** (`contexte/aws/couts-decembre.json`) |
| COST-F4 | Low | Estimation du coût Bedrock : prix codés en dur et périmètre limité à la génération | **Toujours ouvert** | `infra/modules/observability/variables.tf:55-65` ; `infra/modules/observability/main.tf:8-9` ; seul `daily_cost_threshold_usd` est câblé par la couche : `infra/layers/observability/main.tf:68` |
| COST-F5 | Low | `PriceClass_All` codé en dur, indépendamment du forfait CloudFront | **Toujours ouvert** (sans effet constaté) | `infra/layers/edge/main.tf:43` ; forfait optionnel mais `FREE` par défaut : `infra/layers/edge/variables.tf:24-28`, `infra/layers/edge/main.tf:47-55` ; aucune ligne CloudFront dans la facture de décembre |
| COST-F6 | Low | Détection d'anomalies de coûts non codifiée | **Corrigé** | `aws_ce_anomaly_monitor` `CUSTOM` sur `user:Project = rag` et abonnement `IMMEDIATE` ≥ 2 $ vers le sujet du budget : `infra/account/main.tf:125-168`, `infra/account/variables.tf:48-57`, `docs/adr/0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md:21` ; présents en direct (`ce get-anomaly-monitors`, `ce get-anomaly-subscriptions`) |
| COST-F7 | Medium | Le coupe-circuit ne coupe que Bedrock : les coûts propres d'AgentCore ne sont ni coupés, ni estimés, ni surveillés | **Corrigé** | Refus de `bedrock-agentcore:InvokeAgentRuntime` et de `bedrock:ApplyGuardrail` : `infra/modules/budget-guard/main.tf:21-38` ; BFF protégé : `infra/account/variables.tf:36-40` ; action en direct sur 6 rôles dont `rag-dev-bff` et `rag-prod-bff`, statut `STANDBY` (`budgets describe-budget-actions-for-budget`) ; coupure testée de bout en bout, 503 « en pause » : `docs/adr/0100-…:23-27` ; session mesurée (0,0014 à 0,0024 $) : `docs/adr/0093-…:11` ; alarme `agentcore-sessions-high` : `infra/modules/observability/main.tf:418-436`, `docs/adr/0095-alarmes-agentcore.md:23` |
| COST-F8 | Low | Liste des rôles protégés figée à l'application de la couche `account` | **Corrigé** | `env.sh up` réapplique `account` en dernier : `scripts/env.sh:4-6`, `scripts/env.sh:162-164`, `docs/adr/0090-cycle-de-vie-agentcore-et-gains-rapides-de-l-audit.md:16` ; `check` qui signale un environnement sans rôle : `infra/account/main.tf:33-41` |

Bilan : 4 corrigés (F1, F6, F7, F8), 3 toujours ouverts (F2, F4, F5), 0 sans objet. Nouveaux constats : COST-F9 (Medium), COST-F10, COST-F11, COST-F12 (Low), COST-F13 (Info).

## La facture constatée (Cost Explorer, en direct)

| Période | Total | Principaux postes |
|---|---|---|
| Novembre 2026 | 1,21 $ | AgentCore 0,43 ; Secrets Manager 0,33 ; taxe 0,20 ; Haiku 0,19 |
| 1ᵉʳ–2 décembre 2026 | **9,35 $** | Haiku 4,20 ; AgentCore 3,10 ; **taxe 1,56** ; Rerank 3.5 0,19 ; Bedrock (filtre) 0,19 ; Embed v4 0,01 |

Répartition de décembre par étiquette `Environment` (hors taxe, 7,79 $) : **dev 5,60 $ (72 %)**, prod 0,68 $ (9 %), `shared`/`account` 0,01 $, **sans étiquette 1,49 $ (19 %)** (AgentCore 0,62, Haiku 0,61, Rerank 0,19, Cost Explorer 0,06). Budget : dépense réelle 9,351 $, prévision 10,76 $ (`budgets describe-budget`, mis à jour le 2026-12-02 à 17:47).

## Points forts

- **Architecture 100 % à l'usage, sans coût fixe, vérifiée sur la facture** : novembre (compte vide puis reconstruit) à 1,21 $ ; ni NAT, ni VPC, ni concurrence provisionnée ; Runtime arrêté après 300 s d'inactivité et 1 h de vie. — _preuves : `ce get-cost-and-usage` (novembre) ; `infra/modules/agent-runtime/main.tf:172-175` ; `infra/modules/agent-runtime/variables.tf:58-68` ; `docs/architecture/10-agentcore-en-service.md:77`_
- **Coupe-circuit complet et prouvé** : à 100 % du budget, une seule politique coupe modèle, embeddings, filtre `ApplyGuardrail` et appel du Runtime, pour les 6 rôles de dev et de prod ; testé de bout en bout, avec une procédure de test écrite après un incident réel (prod coupée 5 minutes) ; remise en état documentée. — _preuves : `infra/modules/budget-guard/main.tf:17-38`, `infra/modules/budget-guard/main.tf:129-154`, `budgets describe-budget-actions-for-budget` (6 rôles, `STANDBY`), `docs/adr/0100-…:29-43`, `docs/exploitation.md:125-127`_
- **Attribution par environnement de bout en bout** : étiquettes activées par code, profils d'inférence d'application étiquetés, dépense Bedrock désormais lisible par environnement dans Cost Explorer (vérifié). — _preuves : `infra/account/main.tf:117-122`, `docs/adr/0094-…:15-21`, `contexte/aws/profils-application.json`, requête Cost Explorer groupée par `Environment`_
- **Détection précoce à plusieurs étages** : moniteur d'anomalies du projet à 2 $ (10 % du budget, seuil absolu motivé), alertes Budgets 50/80 % et prévision 100 %, alarme de coût Bedrock estimé sur 24 h et alarme de sessions du Runtime (> 100/h) par environnement. — _preuves : `infra/account/main.tf:125-168`, `docs/adr/0093-…:33`, `infra/modules/budget-guard/main.tf:106-125`, `infra/modules/observability/main.tf:233-271`, `infra/modules/observability/main.tf:418-436`, `contexte/aws/alarmes.json`_
- **Concurrence réservée dimensionnée et cohérente** : BFF 1 (dev) / 2 (prod), outils 2 / 4, avec la règle écrite « plafond des outils = réservation du BFF × `RAG_MAX_TOOL_CONCURRENCY` » ; elle borne aussi le débit de dépense. — _preuves : `infra/envs/dev/bff/terraform.tfvars:6`, `infra/envs/prod/bff/terraform.tfvars:5`, `infra/envs/dev/tools/terraform.tfvars:7`, `infra/envs/prod/tools/terraform.tfvars:6`, `contexte/aws/lambda-concurrence.txt`, `docs/adr/0090-…:17`_
- **Arbitrage qualité/coût mesuré avant d'ajouter un service** : le reranker (Cohere Rerank 3.5, +0,002 $ et un appel inter-régions par question) est écarté faute de gain sur Hit@4 ; les extraits enrichis gagnent 3 questions pour **0 $ par question** (payé une fois à l'indexation, contextes versionnés) ; k = 8 écarté (plus de tokens à chaque question). — _preuves : `docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:13-17`, `docs/adr/0101-…:34`, `docs/adr/0101-…:40-45` ; coût du banc visible et ponctuel : Rerank 0,19 $ en décembre_
- **Journaux et traces bornés partout** : Runtime 7 j (dev) / 14 j (prod), Lambda 14 j, `aws/spans` ramené de 30 à 7 j par `env.sh up` ; piste CloudTrail 90 j ; anciennes versions de l'état 90 j ; ECR avec expiration. — _preuves : `contexte/aws/journaux.json`, `scripts/env.sh:165-171`, `infra/account/main.tf:293-307`, `infra/bootstrap/main.tf:64-65`, `infra/modules/container-registry/main.tf:38-55`_
- **Coût unitaire mesuré et publié** : session du Runtime (0,0014 à 0,0024 $), question (0,002 à 0,004 $), release prod (~0,30 $), juges d'évaluation (coût affiché par le script). — _preuves : `docs/adr/0093-…:11`, `docs/architecture/10-agentcore-en-service.md:76-78`, `scripts/evaluate_agentcore.py:222`, `scripts/evaluate_agentcore.py:298`_

## Faiblesses / constats

### [MEDIUM] COST-F9 — Un seul budget pour dev et prod : l'expérimentation en dev (72 % de décembre) peut déclencher le coupe-circuit de la prod _(nouveau)_

- **Preuves :**
  - Un seul budget de compte, une seule action sur les 6 rôles de dev **et** de prod : `infra/account/main.tf:101-110`, `infra/account/variables.tf:13-22` ; en direct, `rag-account-monthly` et ses 6 rôles (`budgets describe-budget-actions-for-budget`).
  - Le choix « couper la prod pour un emballement de dev … c'est voulu » date d'avant la prod (`docs/adr/0061-couche-de-compte-budget-et-coupe-circuit-pour-tous-les-environnements.md:32`) ; le budget par environnement n'était écarté que faute d'attribution Bedrock, « à revoir avec des profils d'inférence applicatifs » (`docs/adr/0061-…:26`). Cette condition est levée (ADR-0094).
  - **9,35 $ dépensés (47 %) au 2 décembre**, dont 5,60 $ étiquetés dev contre 0,68 $ prod (red team, évaluations, banc) ; prévision 10,76 $ (`budgets describe-budget` ; requêtes Cost Explorer).
  - Une coupure ne se lève qu'à la main (budget relevé, puis `RESET_BUDGET_ACTION`) : `docs/exploitation.md:126`.
  - Référence : [COST01-BP03](https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/cost_cloud_financial_management_budget_forecast.html) (budgets filtrés par étiquette).
- **Impact :** une deuxième journée d'expérimentation comparable au 1ᵉʳ décembre (~9 $) dans le mois ferait franchir 20 $ et mettrait **la prod en pause (503) jusqu'à une intervention manuelle**, alors que la prod n'a coûté que 0,68 $. Le coupe-circuit protège bien la facture, mais il sanctionne l'environnement qui n'a pas dépensé. Pas de risque de dépense incontrôlée, d'où `Medium`.
- **Recommandation :** maintenant que l'attribution fonctionne, ajouter dans la couche `account` un **budget dev** filtré sur `user:Environment = dev` (par exemple 12 $) avec sa propre action qui ne coupe que les rôles `rag-dev-*`, et garder le budget de compte (20 $) comme dernier filet commun ; consigner la décision dans un ADR qui précise l'ADR-0061. À défaut, une règle d'exploitation : budget de compte relevé temporairement (et noté) avant une red team ou un banc coûteux.
- **Solution alternative :** compte séparé pour la prod (AWS Organizations), avec son propre budget et son coupe-circuit. Avantages : isolation totale de la facture, y compris de ce qu'AgentCore crée hors étiquettes (voir COST-F10). Inconvénients : Organizations, Identity Center, OIDC et contrats SSM par compte ; refonte de la CI. Effort : L. Impact croisé : security +, reliability + (prod non coupée par dev), operational-excellence −.

### [MEDIUM] COST-F2 — Fenêtre de dépassement du coupe-circuit : le budget de 20 $ n'est pas un plafond strict _(toujours ouvert)_

- **Preuves :**
  - Le délai est désormais **mesuré** : rien de visible pendant 7 h le 2026-12-01, puis 2,20 $ à 18:00 (`docs/adr/0100-…:13-15`), pour une journée finalement facturée **8,88 $** (`contexte/aws/couts-decembre.json`) : Budgets peut voir la dépense avec près d'un jour de retard.
  - Les signaux rapides n'agissent pas : `alarm_actions` = sujet SNS seulement (`infra/modules/observability/main.tf:85-87`) pour `bedrock-cost-daily` (`infra/modules/observability/main.tf:233-241`) et `agentcore-sessions-high` (`infra/modules/observability/main.tf:420-436`) ; « Fenêtre de dépassement inchangée … traitée à part » : `docs/adr/0061-…:35`.
  - Débit maximal borné par la concurrence réservée (BFF 1 en dev, 2 en prod : `contexte/aws/lambda-concurrence.txt`).
- **Impact :** COST-F7 étant corrigé, ce qui échappe encore au plafond est la dépense entre le franchissement réel des 20 $ et sa visibilité dans Budgets (jusqu'à ~24 h). Au débit de 3 questions simultanées (dev + prod), quelques dollars par heure au pire : bornée, signalée par e-mail, d'où `Medium`.
- **Recommandation :** brancher une action automatique sur les alarmes déjà présentes (`bedrock-cost-daily`, `agentcore-sessions-high`) : EventBridge → SSM Automation qui attache `rag-account-deny-bedrock` aux rôles de l'environnement concerné ; Budgets reste le dernier filet.
- **Solution alternative :** quota applicatif de questions par jour (compteur atomique DynamoDB à la demande) vérifié par le BFF avant `InvokeAgentRuntime`, 429 au-delà. Avantages : plafond strict et immédiat, par environnement (traite aussi COST-F9). Inconvénients : une dépendance de plus sur le chemin, quelques centimes par mois. Effort : M. Impact croisé : security +, reliability −/+.

### [LOW] COST-F10 — 19 % de la dépense hors taxe sans étiquette, invisible pour le moniteur d'anomalies du projet _(nouveau)_

- **Preuves :**
  - Décembre : 1,49 $ sans étiquette `Environment` sur 7,79 $ hors taxe (AgentCore 0,62 $, Haiku 0,61 $, Rerank 0,19 $) (Cost Explorer groupé par étiquette).
  - Sources identifiées : génération des contextes par le profil **système** `eu.anthropic…` (`src/rag_app/contexts.py:14`), ingestion laissée volontairement sur le profil système (`docs/adr/0094-…:21`), banc du reranker ; la part AgentCore sans étiquette n'est pas expliquée par le dépôt (vraisemblablement AgentCore Evaluations, non vérifié).
  - Le moniteur du projet ne voit que `user:Project = rag` (`infra/account/main.tf:137-143`) ; le moniteur AWS par défaut, qui couvre le reste, n'alerte qu'à **100 $ et 40 %** (`ce get-anomaly-subscriptions`, `Default-Services-Subscription`) : à cette échelle, il ne signalera jamais rien.
- **Impact :** une dérive sur les usages hors ligne (contextes, bancs, évaluations) n'est détectée que par Budgets, avec son délai (COST-F2).
- **Recommandation :** faire passer `rag_app.contexts` (et l'ingestion) par le profil d'application `rag-dev-llm` / `rag-dev-embedding` ; vérifier l'étiquetage des évaluations AgentCore ; ou ajouter un abonnement à seuil bas (2 $) sur le moniteur par service.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F11 — 80 % du coût d'une session du Runtime est de la mémoire inactive : délai d'inactivité non réajusté après mesure _(nouveau)_

- **Preuves :** mesure du 2026-11-30 : « 0,0014 à 0,0024 $ par session, à 80 % de la mémoire facturée pendant les 300 s d'inactivité » (`docs/adr/0093-…:11`) ; délai toujours à 300 s (`infra/modules/agent-runtime/variables.tf:58-62`) ; la conversation vit dans Memory, pas dans la microVM (`docs/architecture/10-agentcore-en-service.md:77`). AgentCore est le deuxième poste de décembre (3,10 $).
- **Impact :** sur le trafic d'une démo (questions isolées, peu de relances), l'essentiel du coût du Runtime paie une microVM qui attend. Un délai plus court augmente en échange les démarrages à froid (~10 s, `docs/adr/0094-…:29`) pour une relance tardive : arbitrage prix/latence à mesurer (→ 04).
- **Recommandation :** mesurer l'intervalle réel entre deux questions d'une même session (journaux du BFF) et fixer `idle_session_timeout_s` juste au-dessus de son 90ᵉ centile (60 à 120 s), en commençant par la dev ; consigner l'arbitrage.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F12 — Coûts documentés non rapprochés de la facture : « 2,20 $ » pour une journée facturée 8,88 $ _(nouveau)_

- **Preuves :** `docs/architecture/10-agentcore-en-service.md:79` (« Le 1ᵉʳ décembre 2026 … 2,20 $ en tout »), chiffre partiel lu à 18:00 (`docs/adr/0100-…:15`) ; facture du 1ᵉʳ décembre : 8,876 $ (`contexte/aws/couts-decembre.json`, qui fait foi ; l'inventaire du pack, qui reprenait le relevé provisoire, a été corrigé par l'orchestrateur). Le coût « par question » (0,002 à 0,004 $, `docs/architecture/10-agentcore-en-service.md:76`) n'est ni recalculé ni suivi dans le temps (l'estimation du tableau de bord ne couvre que les tokens de génération : COST-F4). **Mise à jour en cours d'audit** : la ligne 79 a été corrigée dans l'arbre de travail (8,88 $, non commité au commit audité `3e78d33d5f74`) ; sa ventilation (3,74 + 3,10 + 1,81 + 0,19 = 8,84 $, sans les postes Bedrock 0,19 $ et Cost Explorer 0,06 $) reste à rapprocher de Cost Explorer. Le constat reste ouvert pour le suivi du coût par question.
- **Impact :** la référence de coût de la documentation de service sous-estime d'un facteur 4 une journée d'activité ; les décisions qui s'y appuient (budget, red team) partent d'un chiffre faux. C'est aussi ce qui rend COST-F9 probable.
- **Recommandation :** corriger le chiffre (8,88 $ dont 1,56 $ de taxe) et dater toute dépense citée « constatée au JJ/MM, Cost Explorer, J+1 » ; recalculer le coût par question sur une semaine de prod (dépense `Environment = prod` / nombre de questions du BFF).
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F4 — Estimation du coût Bedrock : prix codés en dur et périmètre partiel _(toujours ouvert)_

- **Preuves :** prix Haiku 4.5 en dur : `infra/modules/observability/variables.tf:55-65` ; expression limitée à la génération : `infra/modules/observability/main.tf:8-9` ; la couche ne transmet que le seuil : `infra/layers/observability/main.tf:68`. Ni le Runtime (3,10 $ en décembre), ni le filtre `ApplyGuardrail`, ni les embeddings n'entrent dans l'estimation.
- **Impact :** l'alarme de coût quotidien, premier signal rapide (COST-F2), ne voit qu'environ la moitié de la dépense variable et se tromperait en silence sur un changement de modèle.
- **Recommandation :** publier prix et identifiant du modèle dans le contrat de la couche `agent` ; ajouter à l'estimation un terme AgentCore (sessions × coût mesuré par session).
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F5 — `PriceClass_All` codé en dur, indépendamment du forfait _(toujours ouvert)_

- **Preuves :** `infra/layers/edge/main.tf:43` ; forfait conditionnel : `infra/layers/edge/main.tf:47-55`, défaut `FREE` : `infra/layers/edge/variables.tf:24-28`. Aucun coût CloudFront en décembre (Cost Explorer). Référence : [forfait CloudFront à prix fixe](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html).
- **Impact :** nul aujourd'hui ; seulement si `pricing_plan_tier = null` (la classe la plus chère serait gardée sans décision).
- **Recommandation :** `price_class = var.pricing_plan_tier == null ? "PriceClass_100" : "PriceClass_All"`.
- **Solution alternative :** aucune nécessaire.

### [INFO] COST-F13 — Le budget de 20 $ inclut la TVA : budget de service effectif ≈ 16,7 $ ; moniteur du projet pas encore évalué _(nouveau)_

- **Preuves :** `IncludeTax: true` (`budgets describe-budget` ; non fixé dans `infra/modules/budget-guard/main.tf:101-104`) ; taxe 1,56 $ sur 9,35 $ en décembre (Cost Explorer) ; `rag-project` : `LastEvaluatedDate` nul (`ce get-anomaly-monitors`), attendu (« quelques jours d'historique », `docs/adr/0093-…:41`).
- **Impact :** aucun risque ; la documentation (« 20 $ par mois », `docs/exploitation.md:125`) ne dit pas que la taxe y est comptée.
- **Recommandation :** l'écrire, ou fixer `include_tax` explicitement ; vérifier dans une semaine que le moniteur du projet est évalué.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| COST-01 | Modèle de tarification adapté à l'usage (serverless/à la demande vs provisionné/Savings Plans) | Met | `infra/modules/agent-runtime/main.tf:172-175` ; `docs/architecture/10-agentcore-en-service.md:77` ; facture de novembre (1,21 $, Cost Explorer) ; aucun engagement ni capacité provisionnée |
| COST-02 | Aucune ressource inactive/surdimensionnée ; preuves de dimensionnement | Partial | Session mesurée (`docs/adr/0093-…:11`) ; concurrence réservée cohérente (`contexte/aws/lambda-concurrence.txt`, `docs/adr/0090-…:17`) ; mais 80 % du coût de session en inactivité, délai non réajusté (COST-F11) |
| COST-03 | Mise à zéro / arrêt automatique pour le hors-prod et les charges en rafales | Met | `infra/modules/agent-runtime/variables.tf:58-68` ; `docs/architecture/10-agentcore-en-service.md:77` |
| COST-04 | Cycles de vie du stockage (tiering, expiration, conservation des journaux bornée) | Met | `contexte/aws/journaux.json` (7/14 j, `aws/spans` 7 j) ; `scripts/env.sh:165-171` ; `infra/account/main.tf:293-307` ; `infra/bootstrap/main.tf:64-65` ; `infra/modules/container-registry/main.tf:38-55` |
| COST-05 | Étiquettes de répartition des coûts / stratégie d'attribution | Met | `infra/account/main.tf:117-122` ; `ce list-cost-allocation-tags` (3 actives) ; `docs/adr/0094-…:15-21` ; Cost Explorer par `Environment` (81 % hors taxe attribué ; résidu : COST-F10) |
| COST-06 | Budgets/alertes ou détection d'anomalies de coûts | Met | `infra/modules/budget-guard/main.tf:92-154` ; `infra/account/main.tf:125-168` ; `budgets describe-budget-actions-for-budget` ; `docs/adr/0100-…:23-27` (testé) ; limites : COST-F2, COST-F9 |
| COST-07 | Évite les fonctionnalités managées coûteuses quand une option moins chère convient (justifié) | Met | `docs/adr/0101-…:34`, `docs/adr/0101-…:40-45` (reranker écarté) ; `docs/adr/0093-…:30` ; `docs/adr/0095-…:25` (alarmes regroupées) ; `infra/account/main.tf:410-412` |
| COST-08 | Coûts de transfert de données pris en compte (inter-AZ/région/NAT) | Met | pas de NAT (`infra/modules/agent-runtime/main.tf:162-165`, réseau `PUBLIC`) ; appel inter-régions du reranker écarté (`docs/adr/0101-…:40`) ; forfait CloudFront `infra/layers/edge/main.tf:47-55` ; aucun poste de transfert dans la facture |
| COST-09 | Environnements éphémères/dev détruits ou planifiés | Met | `scripts/env.sh:1-14` (`up`/`down`, économie reconnue faible, architecture à l'usage) |
| COST-10 | Coût de l'observabilité borné (rétention, échantillonnage) | Met | `infra/account/variables.tf:59-68` (1 % indexé) ; `contexte/aws/journaux.json` ; CloudWatch 0,006 $ en décembre (Cost Explorer) |
| COST-11 | Usage efficace par unité de valeur métier (métrique indicative) | Partial | `docs/architecture/10-agentcore-en-service.md:76-78` ; `scripts/evaluate_agentcore.py:298` ; coût par question non suivi dans le temps et chiffre de journée faux (COST-F12, COST-F4) |

Calcul : crédits = 1,5 + 0,75 + 1 + 1,5 + 1 + 1 + 1 + 1 + 0,5 + 1 + 0,25 = 10,5 ; poids applicables = 11,5 ; score = 100 × 10,5 / 11,5 = 91,30 → **91** (maturité 5).

Évolution par critère depuis le 2026-10-23 : COST-05 passe de `Partial` à `Met` (étiquettes actives, profils d'application, attribution vérifiée dans la facture) ; COST-02 reste `Partial` (le sujet passe de l'absence de mesure à un délai d'inactivité non réajusté) ; COST-11 reste `Partial` (coût unitaire mesuré une fois, mais non suivi et contredit par la facture) ; les autres sont inchangés.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | COST-F9 : budget dev filtré sur `user:Environment = dev` avec action propre aux rôles `rag-dev-*` ; budget de compte gardé en dernier filet ; ADR qui précise l'ADR-0061 | S |
| P1 | COST-F12 : corriger le coût du 1ᵉʳ décembre dans `docs/architecture/10-agentcore-en-service.md:79` (8,88 $ dont 1,56 $ de taxe) | S |
| P2 | COST-F2 : action automatique sur `bedrock-cost-daily` et `agentcore-sessions-high` (EventBridge → SSM Automation, par environnement) | M |
| P2 | COST-F11 : mesurer l'intervalle entre questions d'une session et réduire `idle_session_timeout_s` (dev d'abord) | S |
| P2 | COST-F10 : contextes et ingestion par les profils d'application ; vérifier l'étiquetage des évaluations | S |
| P3 | COST-F4 : prix et modèle publiés par la couche `agent` ; terme AgentCore dans l'estimation | S |
| P3 | COST-F12 : coût par question de prod recalculé chaque semaine (dépense `Environment = prod` / questions du BFF) | S |
| P3 | COST-F5 : classe de prix conditionnée au forfait | S |
| P3 | COST-F13 : écrire que le budget inclut la taxe ; contrôler l'évaluation du moniteur `rag-project` | S |

## Notes et hypothèses

- Lecture seule stricte : seuls des verbes `describe*`, `get*`, `list*` ont été utilisés ; deux requêtes Cost Explorer (0,02 $), visibles dans la ligne « AWS Cost Explorer » de décembre.
- La facture de décembre ne couvre que deux jours, dont une journée de reconstruction, red team et évaluations : elle n'est pas représentative du régime de croisière ; c'est précisément ce qui rend COST-F9 concret.
- Coût du 1ᵉʳ décembre : `couts-decembre.json` fait foi (8,876 $ ; 0,474 $ le 2 décembre), confirmé par l'auditeur dans Cost Explorer ; le relevé provisoire de 2,20 $ de l'inventaire a été corrigé par l'orchestrateur. La ventilation par poste transmise par l'orchestrateur pour le seul 1ᵉʳ décembre (Haiku 3,74 ; AgentCore 3,10 ; TVA 1,81 ; reranker 0,19 ; Bedrock 0,19 ; Cost Explorer 0,06, soit 9,09 $ en somme) n'est pas cohérente avec le total de 8,88 $ ni avec la requête Cost Explorer de l'auditeur (1ᵉʳ–2 décembre cumulés : Haiku 4,20 ; TVA 1,56) ; le rapport garde les chiffres observés en direct, présentés en cumul sur deux jours. Les montants Cost Explorer d'un jour peuvent encore bouger de quelques centimes.
- L'origine de la dépense AgentCore sans étiquette (0,62 $) n'a pas été établie (hypothèse : AgentCore Evaluations) ; Cost Explorer par type d'usage n'a pas été interrogé pour rester dans la limite de deux requêtes.
- Estimation de COST-F9 : « une deuxième journée comparable » est une hypothèse de l'auditeur, fondée sur le seul 1ᵉʳ décembre.
- Non pénalisé, conformément au contexte : compte unique, région unique, filtre d'attaques en détection.
- Recoupements : COST-F9 et COST-F2 touchent aussi la Fiabilité (03 : prod mise en pause) et la Sécurité (02 : saturation de l'API anonyme) ; ils sont notés ici seulement. COST-F11 recoupe l'Efficacité des performances (04, démarrages à froid). COST-F12 recoupe l'Excellence opérationnelle (01, documentation de service).
