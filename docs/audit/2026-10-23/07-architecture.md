# Architecture — Audit

**Score précédent (2026-10-21) :** 81/100 → **actuel :** 78/100

**Score :** 78/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Cette dimension juge la conception d'ensemble : adéquation du style architectural au problème, frontières et responsabilités des composants, flux et propriété des données, modes d'intégration, cohérence entre frontières, placement de l'état, préoccupations transverses, documentation (C4/ADR) et sa fidélité au code, sobriété, domaines de défaillance, cohérence technologique et extensibilité.

Hors périmètre (renvois) : granularité interne des modules → **Modularité (09)** ; mécanique de couplage → **Découplage (10)** ; tenue en charge → **Scalabilité (11)** ; détails sécurité / fiabilité → **02 / 03** ; conventions Terraform → **08** ; pipeline et exploitation → **01**.

Ré-audit différentiel au commit `3bddbf1d603f` (P8.10 fusionnée). Cible : la décomposition AgentCore (BFF, Runtime, Gateway, Lambda d'outils, Memory, Policy), le cœur partagé `rag_app.handler.answer`, la période de transition à deux architectures, les couches `account`, `tools`, `gateway`, `agent`, `bff`, `edge`, les ADR-0060 à ADR-0087, `docs/roadmap-agentcore.md` et `docs/architecture/`.

Contexte respecté (non compté comme oubli) : démo mono-compte, Bedrock suspendu, prod sans couches, retrait de l'ancienne Lambda et de LangFuse à P8.14, `DEV_DEPLOY_ENABLED=false`, couches AgentCore appliquées à la main, test d'intrusion reporté. Les risques réels que ces choix créent sont signalés à leur juste sévérité (ARC-F8).

Référentiels : AWS Architecture Center et Serverless Lens (API synchrone, origine privée derrière CDN, BFF), modèle C4, ADR (Nygard/MADR), architecture évolutive et migration par étrangleur (*strangler fig*), 12-factor, MCP, multi-comptes AWS.

## Différentiel avec le 2026-10-21

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| ARC-F1 | Medium | La documentation d'architecture ne décrit plus le système livré | Toujours ouvert (aggravé) | `docs/architecture/07-production-aws.md:3`, `:70-71`, `:129-137`, `:165-172` inchangés ; `docs/architecture/README.md:13-15` (07 et 09 « Cible ») ; `docs/architecture/09-agentcore-cible.md:3`, `:14`, `:21` ; `docs/architecture/08-application-rag-app.md:7-20` ; `src/rag_app/__init__.py:6-11` ; `README.md:14` |
| ARC-F2 | Medium | Un seul compte, domaine de défaillance commun à dev et prod ; budget dans la couche dev | Partiellement corrigé | Budget et coupe-circuit dans la couche de compte, pour tous les environnements et les rôles `api`, `agent`, `tools` : `infra/account/main.tf:1-4`, `:11-36`, `infra/account/variables.tf:13-34` (ADR-0061). Compte unique maintenu : `docs/adr/0028-…md:13`, `:25` ; suspension Bedrock du compte toujours active : `docs/roadmap-production.md:9` |
| ARC-F3 | Medium → Low | Contenu de l'index géré à la main, index non versionné | Partiellement corrigé | Index protégé : `infra/modules/vector-store/main.tf:27-32` ; outils alignés sur le contrat : `infra/layers/tools/main.tf:31-34` ; index vide comblé par copie : `scripts/env.sh:140-150`. Reste : nom figé `infra/layers/data/main.tf:12`, modèle d'ingestion pris dans l'environnement de l'opérateur `src/rag_app/ingest.py:5-6`, `:44-48` |
| ARC-F4 | Medium → Low | La porte de qualité de production dépend du laboratoire | Partiellement corrigé | Le nouveau juge AgentCore ne dépend que du paquet : `scripts/evaluate_agentcore.py:47`, testé (`tests/test_evaluate_agentcore.py`). Le garde-fou déterministe, y compris pour le BFF, reste dans le laboratoire : `evaluate.py:18`, `:26` ; installation de tous les groupes en CI : `.github/workflows/deploy-dev.yml:150`, `pyproject.toml:47` |
| ARC-F5 | Low | La porte valide l'origine et non le chemin public | Toujours ouvert | `call_api.py:31-34`, `:41` (Function URL, service `lambda`) ; `scripts/evaluate_agentcore.py:239` (Function URL du BFF) ; `scripts/env.sh:161-168` affiche le domaine sans le sonder |
| ARC-F6 | Low | LangFuse sur le chemin critique de chaque réponse | Corrigé | Hors du chemin servi : `infra/layers/agent/main.tf:117` (`RAG_LANGFUSE_ENABLED = "false"`), traces ADOT par l'exportateur du conteneur (`Dockerfile.runtime:45-47`). Ancienne Lambda : envoi borné à 2 s et protégé (`src/rag_app/config.py:73`, `src/rag_app/tracing.py:51-57`) ; retrait à P8.14 |
| ARC-F7 | Info | Autorisations d'invocation de la fonction gérées par la couche edge | Toujours ouvert (étendu au BFF) | `infra/modules/frontend/main.tf:219-236` ; fonction lue dans le contrat `api` ou `bff` : `infra/layers/edge/main.tf:11-19`, `:39-41` ; aucune mention dans les README des couches `bff` et `edge` |

Bilan : 1 corrigé, 3 partiellement corrigés, 3 toujours ouverts, 0 sans objet. Nouveaux constats : ARC-F8 à ARC-F12.

## Ce que la migration AgentCore apporte à l'architecture

- **Décomposition** : la Lambda monolithique (agent + outils + accès aux données) devient cinq composants à responsabilité unique : BFF (accès public anonyme, validation gratuite, traduction de l'enveloppe), Runtime (raisonnement), Gateway + Policy (exposition et contrôle des outils), Lambda d'outils (accès à l'index), Memory (état de conversation). C'est une séparation raisonnement / action conforme à MCP, justifiée et chiffrée par l'ADR-0070.
- **ADR et code** : les 18 ADR de la migration (0070-0087) sont fidèles au code examiné : enveloppe toujours 200 (ADR-0081 ↔ `src/rag_app/runtime.py:12-14`, `:81-84`), BFF sans nouvelle tentative et délai = délai de la Lambda − 5 s (ADR-0082 ↔ `src/rag_bff/handler.py:45-53`, `infra/modules/bff/main.tf:113`), mémoire 7 jours relue sur 1 h (ADR-0084 ↔ `infra/layers/agent/main.tf:79-83`, `src/rag_app/memory.py:28-30`), outils découverts (ADR-0078 ↔ `src/rag_app/gateway.py:152-154`). Les statuts sont tenus (ADR-0079 marqué « remplacé en partie par ADR-0081 »). En revanche, les vues de synthèse ont décroché (ARC-F1).
- **Cœur partagé** : `rag_app.handler.answer` donne le même comportement (validation, classement 400/503/500, journal `answered`) à la Lambda et au Runtime. C'est un vrai point fort de la transition, mais il est logé dans le module du point d'entrée Lambda, qui doit disparaître (ARC-F9).
- **Transition** : la bascule est réversible par une seule variable (`api_component`, contrats de même forme). Mais la chaîne de livraison codifiée vise toujours l'ancienne architecture, et P8.14 cumule quatre changements structurants (ARC-F8).

## Points forts

- **Style AgentCore justifié, chiffré, et limité à ce qui sert l'application** : chaque service a une raison, les options écartées sont motivées (Harness seul, JWT navigateur, Runtime public, VPC, mémoire longue, évaluation en ligne), Browser et Code Interpreter restent hors du chemin public. — _preuve : `docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md:26-52`, `docs/architecture/09-agentcore-cible.md:39-41`_
- **Chaîne d'identités fermée à chaque saut** : le Runtime n'accepte que le rôle du BFF, la Gateway que celui du Runtime (et le testeur en dev), et Cedar n'autorise que deux outils avec des paramètres valides. — _preuve : `infra/layers/agent/main.tf:102-103`, `infra/modules/agent-runtime/main.tf:214-217`, `infra/layers/gateway/main.tf:48-49`, `infra/layers/gateway/main.tf:116-133`_
- **Un seul cœur métier pour deux enveloppes** : validation, classement des erreurs et journalisation identiques entre la Lambda et le Runtime ; l'enveloppe du Runtime est retraduite en vrai code par le BFF. — _preuve : `src/rag_app/handler.py:153-189`, `src/rag_app/runtime.py:75-84`, `src/rag_app/errors.py:55-72`, `src/rag_bff/handler.py:155-173`_
- **BFF réellement mince** : contrôles gratuits avant de réveiller le Runtime, aucune nouvelle tentative (une question coûte des appels au modèle), mêmes événements de journal que l'ancienne Lambda, donc observabilité inchangée lors de la bascule. — _preuve : `src/rag_bff/handler.py:45-53`, `:73-88`, `:159-171`_
- **Bascule réversible par contrat de même forme** : le contrat `bff` publie les mêmes clés que `api`, et la façade choisit l'un ou l'autre par une variable validée. C'est un patron « étrangleur » propre. — _preuve : `infra/layers/bff/main.tf:37-51`, `infra/layers/edge/main.tf:11-19`, `infra/layers/edge/variables.tf:41-49`, `infra/envs/dev/edge/terraform.tfvars`_
- **Outils hors de l'agent, découverts par MCP, schéma à source unique** : l'agent reçoit les outils annoncés (et filtrés par Cedar) ; la description vient d'un seul fichier, testé avec la Lambda et chargé par la Gateway. `get_article` lit par clé, sans Bedrock. — _preuve : `src/rag_app/gateway.py:152-154`, `src/rag_app/agent.py:112-116`, `infra/layers/gateway/main.tf:43-44`, `src/rag_tools/tools.py:106-131`_
- **État de conversation placé délibérément et dégradable** : événements par session, 7 jours au plus, une heure relue, effacement à la demande, sans mémoire longue. Une panne de la mémoire n'empêche jamais de répondre. — _preuve : `src/rag_app/memory.py:1-11`, `:63-69`, `infra/layers/agent/main.tf:75-83`, `src/rag_app/runtime.py:68-80`_
- **Garde-fous de compte sortis des environnements** : budget, coupe-circuit, Transaction Search et piste CloudTrail dans la couche `account`, qui protège les rôles Bedrock de chaque environnement. — _preuve : `infra/account/main.tf:1-36`, `infra/account/main.tf:78-86` (ADR-0061)_
- **Racines d'environnement réduites à l'identité** (ADR-0063) ; la logique est dans `infra/layers/*`, ce qui rend la future prod AgentCore peu coûteuse à écrire. — _preuve : `infra/envs/dev/agent/main.tf:5-15`, `infra/envs/dev/tools/main.tf:5-12`_
- **Cohérence index ↔ modèle côté lecture** : la Lambda d'outils tire le modèle d'embedding du contrat de la couche data, et l'index ne peut plus être remplacé à vide. — _preuve : `infra/layers/tools/main.tf:31-34`, `infra/modules/vector-store/main.tf:27-32`_
- **Corpus de décisions tenu à jour** : 87 ADR, dont 18 pour la migration, chacun avec une section « Constaté » ; feuille de route à jour au commit audité. — _preuve : `docs/adr/README.md:78-95`, `docs/roadmap-agentcore.md:9-19`_

## Faiblesses / constats

### [MEDIUM] ARC-F8 — Période de transition : l'architecture servie n'a aucune chaîne de livraison codifiée, et P8.14 regroupe quatre changements structurants

- **Preuves :**
  - `.github/workflows/deploy-dev.yml:1-6`, `:102-133` : la seule chaîne de déploiement codifiée applique `data → app → edge`, construit l'image de l'ancienne Lambda (`:72` ne surveille pas `Dockerfile.runtime`, `src/rag_bff`, `src/rag_tools` ; `:99` construit `Dockerfile`), puis évalue et promeut la Lambda (`:152-167`). `.github/workflows/deploy-prod.yml:55-84` fait de même pour la prod.
  - `.github/workflows/deploy-dev.yml:15`, `:51` : l'interrupteur ne coupe que le déclenchement au push ; un lancement manuel recrée l'ancienne Lambda et juge un système qui n'est plus servi (`infra/envs/dev/edge/terraform.tfvars` : `api_component = "bff"`).
  - `scripts/env.sh:153` : `up dev` réapplique la couche `app` (l'ancienne Lambda), alors que `infra/account/main.tf:11-13` constate que « dev n'a plus de couche app ».
  - `infra/modules/agent-runtime/main.tf:183-187` et `docs/adr/0080-l-agent-sur-agentcore-runtime.md:18` : l'endpoint `live` suit par défaut la dernière version. Le patron « évaluer la version candidate avant de la servir » (ADR-0065) n'a pas d'équivalent pour le Runtime : appliquer la couche `agent`, c'est servir.
  - `docs/roadmap-agentcore.md:71`, `:118-122` : P8.14 regroupe la prod AgentCore, la réécriture de la CI, le retrait de l'ancienne Lambda et celui de LangFuse.
- **Impact :** pendant une transition dont la fin dépend du retour de Bedrock (date inconnue), deux architectures coexistent dans le code, les scripts et la CI, alors qu'une seule est servie. La seule automatisation encore vivante vise la mauvaise. Toute modification des couches `tools`, `gateway`, `agent` ou `bff` passe en service sans porte de qualité ni étape « candidate ». La fin de migration devient un *big bang* : quatre changements structurants dans une même phase, sur la prod, à l'aveugle tant que Bedrock reste suspendu. Le risque ne concerne que dev aujourd'hui (la prod est vide), d'où Medium et non High.
- **Recommandation :** sortir de P8.14 ce qui ne demande pas de modèle, et le faire maintenant :
  1. réécrire `deploy-dev` pour la chaîne servie (`data → tools → gateway → agent → bff → edge`, image `Dockerfile.runtime`, paquets zip), avec un test de fumée qui accepte le 503 « en pause » tant que Bedrock est suspendu ;
  2. donner au Runtime une étape candidate : publier la version, l'évaluer par l'endpoint `DEFAULT` (qui suit la dernière version), puis déplacer `live` (`endpoint_version`), comme l'alias `live` de la Lambda ;
  3. retirer `app` de `env.sh up dev` (ou le conditionner à `api_component = "api"`) ;
  4. garder pour P8.14 la prod et les retraits seulement, en deux PR distinctes.
- **Solution alternative :** figer explicitement l'ancienne chaîne (désactiver `workflow_dispatch` de `deploy-dev` et `deploy-prod` jusqu'à P8.14) et documenter une procédure manuelle de livraison AgentCore (plan, apply, `invoke_runtime.py`, `call_bff.py`).
  - Avantages : effort minime, supprime le risque de juger le mauvais système.
  - Inconvénients : la nouvelle architecture reste sans porte automatisée ; le *big bang* de P8.14 demeure.
  - Effort : S (alternative) ou M (recommandation).
  - Impact sur les autres piliers : excellence opérationnelle +, fiabilité +, maintenabilité +.

```mermaid
flowchart LR
  PR["PR fusionnée (develop)"] --> IMG["Image Dockerfile.runtime<br/>+ zip bff / tools"]
  IMG --> L1["tools → gateway → agent<br/>(nouvelle version, live inchangé)"]
  L1 --> EV{"Évaluation par l'endpoint DEFAULT<br/>(garde-fou déterministe + juges AgentCore<br/>si Bedrock disponible)"}
  EV -- vert --> LIVE["endpoint_version → live"]
  LIVE --> L2["bff → edge"]
  L2 --> SMOKE["Fumée par CloudFront<br/>/api/health 200, /api/ask 200|503"]
  EV -- rouge --> STOP["live inchangé"]
```

### [MEDIUM] ARC-F1 — La documentation d'architecture ne décrit plus le système livré (toujours ouvert, aggravé)

- **Preuves :**
  - `docs/architecture/07-production-aws.md` est inchangé depuis le 2026-10-21 : statut « cible (à construire) » (`:3`), « trace (asynchrone) » et « streaming possible » (`:70-71`), modules sans `budget-guard`, `contract-*`, `rag-tools`, `agentcore-gateway`, `agent-runtime`, `bff` (`:129-137`), couches limitées à `data/app/edge/observability` (`:142-149`), CI « Fusion dans main → experiment.py » (`:165-172`).
  - `docs/architecture/README.md:13-15` : 07 et 09 sont tous deux « Cible ». `docs/architecture/09-agentcore-cible.md:3` dit que l'architecture en service « reste celle de 07 jusqu'à la bascule (P8.6) », alors que la bascule est faite (`docs/roadmap-agentcore.md:71`). `:14` annonce une mémoire « TTL ~1 h » (ADR-0084 : 7 jours, une heure relue), et `:21` une évaluation « en CI », qui n'est pas branchée (`docs/roadmap-agentcore.md:92`).
  - `docs/architecture/08-application-rag-app.md:7-20` ignore `runtime`, `gateway`, `memory`, `errors`, `tracing`, le cœur `answer`, et les paquets `rag_bff` et `rag_tools`. `src/rag_app/__init__.py:6-11` omet `handler`, `runtime`, `gateway`, `memory`, `errors` et `tracing`. L'exemple de `src/rag_app/config.py:7-8` cite des modèles non retenus.
  - `README.md:14` décrit encore la cible « Lambda » sans AgentCore. `docs/adr/README.md:32` laisse l'ADR-0024 « Accepté » alors que l'ADR-0070 le remplace en partie (`docs/adr/0070-…md:5`) ; l'ADR-0055 (LangFuse en production) reste « Accepté » (`docs/adr/README.md:63`).
  - `docs/roadmap-agentcore.md:56` parle de modules `tool-gateway` et de couches `layers/agent` et `layers/tools` ; le module s'appelle `agentcore-gateway`.
- **Impact :** les ADR et la feuille de route sont exacts, mais aucune vue de synthèse ne montre le système servi (BFF → Runtime → Gateway → outils, Memory, chaîne d'identités). Un relecteur, ou le correcteur de P8.14, part soit d'une vue périmée (07), soit d'une vue « cible » inexacte sur trois points (09). C'est précisément la documentation dont P8.14 aura besoin pour écrire la prod et réécrire la CI.
- **Recommandation :** passer 07 au statut « historique (architecture Lambda, remplacée en dev par 09) » ; passer 09 au statut « réalisé (dev) » et corriger mémoire, évaluation et CI ; réécrire 08 avec les deux points d'entrée autour du cœur, plus `rag_bff` et `rag_tools` ; mettre à jour `README.md` et les statuts des ADR-0024, 0039 et 0055 (« remplacé en partie par ADR-0070/0079/0085 »). Ajouter au modèle de PR une case « vue d'architecture mise à jour ».
- **Solution alternative :** générer la vue des couches et contrats depuis `infra/layers/*/main.tf` (modules `contract-read`/`contract-publish`) par un script en pre-commit. Avantage : aucune dérive de topologie. Inconvénient : les vues dynamiques restent manuelles. Effort : M.

### [MEDIUM] ARC-F2 — Un seul compte forme un domaine de défaillance commun à dev et prod (partiellement corrigé)

- **Preuves :**
  - Corrigé : budget, coupe-circuit et rôles protégés de tous les environnements (`api`, `agent`, `tools`) sont dans la couche de compte (`infra/account/main.tf:1-36`, `infra/account/variables.tf:13-34`, ADR-0061).
  - Reste : `docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`, `:25` (isolation seulement logique). `docs/roadmap-production.md:9` : la suspension de Bedrock au niveau du compte, toujours en cours, bloque aujourd'hui toute la vérification de P8 : c'est la matérialisation exacte de ce domaine de défaillance commun.
  - La liste des rôles protégés est lue dans les contrats au moment où la couche `account` (appliquée à la main) est appliquée (`infra/account/main.tf:14-24`). Un environnement créé ensuite n'est protégé qu'après réapplication, et le contrôle n'est qu'un avertissement (`check`, `:28-36`).
- **Impact :** quotas Bedrock et AgentCore, suspension, piste et coupe-circuit sont communs. La création de la prod AgentCore (P8.14) dans le même compte reconduit ce risque, avec en plus une étape manuelle (réappliquer `account`) dont dépend la protection budgétaire de la prod.
- **Recommandation :** décider à P8.14 d'un compte prod distinct dans l'organisation existante (modules et couches déjà indépendants du compte). À défaut, transformer le `check` en `precondition` bloquante pour l'environnement visé et inscrire « réappliquer `account` » dans `scripts/env.sh up`.
- **Solution alternative :** compte prod séparé + SCP (régions UE, Budgets non désactivables).
  - Avantages : vraie frontière de défaillance, quotas et suspension isolés, coûts attribuables (COST-F1).
  - Inconvénients : second backend d'état, rôles OIDC par compte, Transaction Search et piste par compte.
  - Effort : M.
  - Impact sur les autres piliers : fiabilité +, sécurité +, coût neutre, excellence opérationnelle légèrement −.

### [LOW] ARC-F3 — Le contenu de l'index reste géré hors pipeline, sans version (partiellement corrigé)

- **Preuves :** corrigé : `prevent_destroy` sur l'index (`infra/modules/vector-store/main.tf:27-32`), modèle lu dans le contrat par les outils (`infra/layers/tools/main.tf:31-34`), index vide comblé par copie dans `scripts/env.sh:140-150`. Reste : nom d'index littéral (`infra/layers/data/main.tf:12`), alors que la migration prévue (« un nouvel index, alimenté puis désigné dans le contrat », `infra/modules/vector-store/main.tf:28-29`) exige un nom variable ; l'ingestion prend le modèle dans l'environnement de l'opérateur et ne contrôle que la dimension (`src/rag_app/ingest.py:5-6`, `:44-48`).
- **Impact :** la perte d'index n'est plus possible par Terraform (sévérité abaissée). Mais une ingestion avec un modèle de même dimension que celui du contrat produirait des résultats faux en silence, et le changement de modèle n'a pas encore de chemin bleu/vert.
- **Recommandation :** `rag_app.ingest` lit `/rag/<env>/vector-store/embedding-model` et refuse un autre modèle ; `index_name` devient une variable de la couche data (`constitution-articles-v<n>`).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F4 — Le garde-fou déterministe reste dans le laboratoire (partiellement corrigé)

- **Preuves :** le nouveau juge (`scripts/evaluate_agentcore.py:47`) ne dépend que de `rag_app` et il est testé. Mais `evaluate.py:26` importe toujours `config` du laboratoire, et c'est encore lui qui juge le BFF (`evaluate.py:18`). La CI installe tous les groupes, `lab` compris (`.github/workflows/deploy-dev.yml:150`, `pyproject.toml:47`). Aucun test de `gate()` dans `tests/`.
- **Impact :** sévérité abaissée, car le garde-fou n'est pas exécuté aujourd'hui (CI suspendue) et son successeur est propre. Le risque se reporte sur P8.14 : la CI réécrite héritera de la dépendance au laboratoire si elle reprend `evaluate.py`.
- **Recommandation :** à la réécriture de la CI (ARC-F8), porter les contrôles à mots-clés et de pages dans `scripts/evaluate_agentcore.py` (ou `rag_app.evaluation`), et exécuter avec `--no-default-groups --group dev --group runtime`.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F5 — La porte de qualité valide l'origine et non le chemin public (toujours ouvert)

- **Preuves :** `call_api.py:31-34`, `:41` (Function URL signée pour le service `lambda`), `scripts/evaluate_agentcore.py:239` (Function URL du BFF). `scripts/env.sh:161-168` affiche le domaine CloudFront sans l'interroger. Le passage par CloudFront n'a été vérifié qu'à la main (`docs/adr/0083-la-facade-publique-sur-agentcore.md`, section « Constaté »).
- **Impact :** une régression de la façade (politique d'origine, WAF, OAC, en-tête `x-session-id` transmis, CSP) passerait les portes. Avec la mémoire, l'en-tête de session devient fonctionnel : sa perte entre CloudFront et le BFF dégraderait les questions de suivi en silence (le BFF crée alors une session neuve, `src/rag_bff/handler.py:91-94`).
- **Recommandation :** test de fumée par `/rag/<env>/edge/distribution-domain` dans la CI réécrite et dans `env.sh up` : `GET /api/health` = 200, `POST /api/ask` = 200 ou 503 « en pause », deux questions de même session (`remembered_turns`), Function URL non signée = 403.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F9 — Le cœur partagé vit dans le module du point d'entrée Lambda, promis au retrait

- **Preuves :** `src/rag_app/runtime.py:31` (`from rag_app.handler import answer, configure_local_logging`). `src/rag_app/handler.py:1-15` se présente comme le point d'entrée Lambda, mais porte aussi le cœur `answer` (`:153-189`), qui dépend directement du traçage LangFuse (`:28`, `:58-63`, `:160-182`). Décision consignée dans `docs/adr/0079-contrat-http-du-runtime.md` (« Un cœur commun : `rag_app.handler.answer` »).
- **Impact :** le retrait de l'ancienne Lambda et de LangFuse (P8.14) touche le module dont dépend le Runtime. Le risque est de casser le Runtime en supprimant « la Lambda », ou de garder un module `handler` Lambda vestigial. Le nom induit en erreur sur ce qui est partagé.
- **Recommandation :** avant P8.14, extraire `answer`, `format_sources` et `log` dans `rag_app/service.py`. `handler` (Lambda) et `runtime` deviennent deux adaptateurs minces. Le traçage est injecté (paramètre ou crochet) au lieu d'être importé par le cœur. Renvoi : MOD-F6 (Modularité).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F10 — Le format de l'index est un contrat implicite entre l'indexeur (`rag_app`) et la Lambda d'outils (`rag_tools`)

- **Preuves :** l'écriture des clés est dans `src/rag_app/store.py:79-82` (`vector_id`) ; leur lecture est dans `src/rag_tools/tools.py:16-19` (`CONSTITUTION_KEY_PREFIX`, recopié). La normalisation des numéros est recopiée (`src/rag_tools/tools.py:31-34`, « même règle que rag_app.store »), de même que le sur-échantillonnage (`:23-24`). La requête d'embedding Cohere est réécrite à la main (`:134-141`), alors que l'ingestion passe par LangChain (`src/rag_app/ingest.py:15`, `:40`). `tests/test_tools.py:15-19` recopie des clés littérales ; aucun test ne relie `vector_id` au préfixe lu.
- **Impact :** la séparation des outils (ADR-0072) a déplacé la frontière des données entre deux paquets sans contrat écrit. Un changement du format de clé, de la normalisation ou de la requête d'embedding (montée de version de `langchain-aws`, autre modèle Cohere) dégraderait `get_article` (« Aucun article ») ou la recherche, en silence et sans échec de test.
- **Recommandation :** un module de contrat d'index partagé (format de clé, normalisation), empaqueté avec les deux, ou au minimum un test de contrat qui fabrique une clé par `vector_id` et la retrouve par `article_keys`, et qui compare l'embedding de requête de `rag_tools` à celui de `BedrockEmbeddings` sur une doublure. Renvois : MOD-F4 (Modularité), DEC (Découplage).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F11 — Pas de délai de bout en bout : le Runtime continue et mémorise après l'abandon du BFF

- **Preuves :** le BFF abandonne à 25 s, sans nouvelle tentative (`src/rag_bff/handler.py:46-51`, `infra/modules/bff/main.tf:113`). Le Runtime n'a pas d'échéance globale : jusqu'à 10 étapes (`src/rag_app/config.py:67`), chacune bornée séparément (`:38-40` ; outils : 20 s par appel, `src/rag_app/gateway.py:148-149`). L'échange est enregistré en mémoire dès qu'`answer` réussit, que le BFF attende encore ou non (`src/rag_app/runtime.py:75-80`).
- **Impact :** sur une question longue, le visiteur reçoit un 503 « ne répond pas assez vite », mais l'agent consomme jusqu'au bout. La mémoire contient alors une réponse jamais montrée, que la question suivante utilisera comme contexte. Un nouvel essai du visiteur repose la question : la dépense est doublée. L'état de conversation diverge ainsi de ce que le visiteur a vu.
- **Recommandation :** transmettre une échéance dans la charge utile (`deadline_ms`, posée par le BFF), la vérifier entre les étapes du graphe et avant `remember`. À défaut, borner le Runtime sous le délai du BFF. Renvois : REL (03), PERF (04).
- **Solution alternative :** aucune nécessaire.

### [INFO] ARC-F7 — Les autorisations d'invocation de la fonction exposée sont gérées par la couche edge (toujours ouvert, étendu au BFF)

- **Preuves :** `infra/modules/frontend/main.tf:219-236`, fonction et alias lus dans le contrat `api` ou `bff` (`infra/layers/edge/main.tf:11-19`, `:39-41`).
- **Impact :** cohérent (l'autorisation dépend de l'ARN de la distribution). Mais recréer la fonction du BFF supprime ses autorisations jusqu'à la réapplication d'edge. L'ordre de `scripts/env.sh` le respecte ; la dépendance n'est écrite dans aucun README de couche.
- **Recommandation :** une ligne dans les README des couches `bff` et `edge`.
- **Solution alternative :** aucune. L'approche actuelle est appropriée.

### [INFO] ARC-F12 — La chaîne d'identités repose sur des noms de rôles réservés, recopiés dans quatre couches

- **Preuves :** `infra/layers/gateway/main.tf:9-12` (`rag-<env>-runtime`), `infra/layers/agent/main.tf:102-103` (`rag-<env>-bff`), `infra/layers/bff/main.tf:27-28`, `infra/account/main.tf:17-24`.
- **Impact :** c'est le choix voulu pour casser les dépendances circulaires (la Gateway doit accepter le Runtime avant qu'il existe ; le Runtime, le BFF), et il est documenté (ADR-0075, ADR-0082). Un renommage échoue de façon sûre (refus), mais il doit être fait à quatre endroits.
- **Recommandation :** centraliser la convention (sortie d'un petit module `naming` ou `locals` partagés par les modules de couche). Renvoi : DEC (Découplage).
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| ARC-01 | Style architectural adapté au problème et justifié (poids 1,5) | Met | `docs/adr/0070-…md:26-52` ; BFF justifié par l'impossibilité de signer vers AgentCore depuis CloudFront (`:16`) ; `docs/architecture/09-agentcore-cible.md:39-41` |
| ARC-02 | Frontières de composants nettes, responsabilités uniques (1,5) | Partial | BFF / Runtime / Gateway / outils / Memory nets (`src/rag_bff/handler.py:1-15`, `src/rag_app/runtime.py:1-23`, `src/rag_tools/handler.py:1-11`) ; cœur partagé logé dans le point d'entrée Lambda (`src/rag_app/runtime.py:31`), ARC-F9 ; garde-fou dans le laboratoire (`evaluate.py:26`), ARC-F4 |
| ARC-03 | Flux et propriété des données explicites, sans état partagé ambigu (1,5) | Partial | Contrats SSM (`infra/layers/*/main.tf`), mémoire par session (`src/rag_app/memory.py:1-11`) ; format de l'index implicite entre deux paquets (`src/rag_app/store.py:79-82` / `src/rag_tools/tools.py:16-19`), ARC-F10 ; ingestion hors contrat (`src/rag_app/ingest.py:44-48`), ARC-F3 |
| ARC-04 | Modes d'intégration appropriés (1,0) | Met | Synchrone justifié ; MCP par la Gateway (`src/rag_app/gateway.py:1-9`) ; enveloppe (`src/rag_app/runtime.py:12-14`, ADR-0081) ; contrats SSM entre couches |
| ARC-05 | Cohérence et idempotence entre frontières (1,0) | Met | Ingestion idempotente (`src/rag_app/ingest.py:38-61`) ; BFF sans nouvelle tentative (`src/rag_bff/handler.py:45-53`) ; codes conservés de bout en bout (`src/rag_bff/handler.py:155-173`) ; remarque ARC-F11 (échéance non propagée) |
| ARC-06 | Absence d'état / placement de l'état délibéré (1,0) | Met | `infra/layers/agent/main.tf:75-83`, `src/rag_app/memory.py:25-30`, `src/rag_app/runtime.py:68-80`, `src/rag_app/handler.py:38-55` |
| ARC-07 | Préoccupations transverses homogènes (1,0) | Met | Identité SigV4 à chaque saut (`infra/layers/agent/main.tf:102-103`, `infra/layers/gateway/main.tf:48-49`) ; mêmes événements de journal (`src/rag_bff/handler.py:159-171`) ; configuration `RAG_*` (`infra/layers/agent/main.tf:108-119`) ; masquage des traces hors dev (`infra/layers/agent/main.tf:57-73`). Traces de la Gateway et des outils encore absentes (`docs/roadmap-agentcore.md:85`) : renvoi pilier 01 |
| ARC-08 | Conception documentée (schémas, ADR) et conforme au code (1,0) | Partial | 87 ADR fidèles au code (`docs/adr/README.md:78-95`) ; vues de synthèse périmées (`docs/architecture/07-production-aws.md:3`, `docs/architecture/09-agentcore-cible.md:3`, `:14`, `:21`, `docs/architecture/08-application-rag-app.md:7-20`, `README.md:14`), ARC-F1 |
| ARC-09 | Pas de sur-ingénierie ni de complexité accidentelle (1,0) | Partial | AgentCore limité à ce qui sert (`docs/adr/0070-…md:38`, `:42-52`) ; mais deux architectures entretenues en parallèle, dont une seule servie et l'autre seule automatisée (`.github/workflows/deploy-dev.yml:102-133`, `scripts/env.sh:153`, `pyproject.toml:46-49`), ARC-F8 |
| ARC-10 | Domaines de défaillance intentionnels (rayon d'impact) (1,0) | Partial | Pannes isolées : `get_article` sans Bedrock (`src/rag_tools/tools.py:106-131`), mémoire non bloquante (`src/rag_app/runtime.py:68-80`), 400 sans réveiller le Runtime (`src/rag_bff/handler.py:73-88`), couche de compte (`infra/account/main.tf:1-36`) ; compte unique (`docs/adr/0028-…md:25`, `docs/roadmap-production.md:9`), ARC-F2 |
| ARC-11 | Choix technologiques cohérents et justifiés (1,0) | Met | Python 3.13 et uv partout (`pyproject.toml:5`, `Dockerfile.runtime:11-14`) ; BFF et outils en zip sur la bibliothèque standard et boto3, justifiés (ADR-0072, ADR-0082) ; client MCP maison justifié (ADR-0078) ; Terraform seul outil d'IaC |
| ARC-12 | Extensibilité sans refonte (1,0) | Met | Nouvel outil = cible + schéma + politique Cedar (`infra/layers/gateway/main.tf:33-50`, `:116-133`) ; l'agent découvre ses outils (`src/rag_app/gateway.py:152-154`) ; contrat de même forme `api`/`bff` (`infra/layers/edge/main.tf:11-19`) ; modules de couche (ADR-0063) |

Calcul : Σ(crédit × poids) = 1,5 + 0,75 + 0,75 + 1 + 1 + 1 + 1 + 0,5 + 0,5 + 0,5 + 1 + 1 = 10,5 ; Σ poids = 13,5 ; score = 100 × 10,5 / 13,5 = **78** → maturité **4 (Managed)**.

Évolution : ARC-09 passe de Met à Partial (complexité de la période à deux architectures, ARC-F8). Les autres verdicts sont inchangés : les progrès (couche de compte, index protégé, LangFuse hors chemin, décomposition AgentCore) compensent sans les annuler les nouveaux écarts (cœur logé dans la Lambda, contrat d'index implicite, documentation plus en retard).

## Améliorations prioritaires

| priorité | action | effort |
|----------|--------|--------|
| P1 | Sortir de P8.14 ce qui se fait sans modèle : CI de la chaîne servie (`tools → gateway → agent → bff → edge`), étape candidate du Runtime (endpoint `DEFAULT`, puis `endpoint_version`), `app` retiré de `env.sh up dev`, `workflow_dispatch` de l'ancienne chaîne figé (ARC-F8) | M |
| P1 | Mettre à jour les vues : 07 « historique », 09 « réalisé (dev) » corrigé (mémoire, évaluation, CI), 08 réécrit (deux adaptateurs autour du cœur, `rag_bff`, `rag_tools`), `README.md`, statuts des ADR-0024, 0039, 0055 (ARC-F1) | S |
| P2 | Extraire le cœur dans `rag_app/service.py`, traçage injecté, avant le retrait de la Lambda (ARC-F9) | S |
| P2 | Contrat d'index partagé ou test de contrat `vector_id` ↔ `article_keys` et embedding de requête (ARC-F10) ; ingestion qui lit le modèle dans le contrat, `index_name` variable (ARC-F3) | S |
| P2 | Décider à P8.14 d'un compte prod distinct ; sinon `precondition` bloquante et réapplication de `account` dans `env.sh up` (ARC-F2) | M |
| P3 | Échéance de bout en bout propagée du BFF au Runtime, vérifiée entre les étapes et avant `remember` (ARC-F11) | S |
| P3 | Test de fumée par CloudFront, avec contrôle de la session (ARC-F5) ; garde-fou déterministe porté hors du laboratoire (ARC-F4) | S |
| P4 | Documenter la dépendance edge → fonction exposée (ARC-F7) ; centraliser les noms réservés (ARC-F12) | S |

**État cible (synthèse de ARC-F8, F9 et F10) :**

```mermaid
flowchart TB
  subgraph pkg["Code"]
    SVC["rag_app.service.answer<br/>(cœur, traçage injecté)"]
    RT["rag_app.runtime<br/>(adaptateur AgentCore)"] --> SVC
    IDX["contrat d'index partagé<br/>(clé, normalisation, requête d'embedding)"]
    ING["rag_app.ingest"] --> IDX
    TL["rag_tools"] --> IDX
  end
  subgraph ci["CI dev (avant P8.14)"]
    A["tools → gateway → agent (candidat)"] --> G{"garde-fou (DEFAULT)"} -->|vert| L["live → bff → edge → fumée CloudFront"]
  end
  subgraph p814["P8.14 (réduit)"]
    P["prod AgentCore (compte prod ?)"] --> R["retraits : app, rag-api, LangFuse"]
  end
  ci --> p814
```

## Notes et hypothèses

- Mode statique : aucun appel AWS. La conformité du déployé au code n'est pas vérifiée ; on s'appuie sur les sections « Constaté » des ADR et sur la feuille de route.
- Lu intégralement : `src/rag_app/{handler,runtime,memory,gateway,agent,errors,config,tracing,ingest}.py`, `src/rag_bff/handler.py`, `src/rag_tools/{handler,tools}.py`, `infra/layers/{data,tools,gateway,agent,bff,edge}/main.tf`, toutes les racines `infra/envs/*/*/main.tf`, `infra/account/main.tf` (en-tête, contrats, données CloudTrail), `.github/workflows/{deploy-dev,pull-request}.yml`, `Dockerfile.runtime`, `pyproject.toml`, `docs/architecture/{README,07,08,09}.md`, `docs/roadmap-agentcore.md`, ADR-0070. Ciblés : ADR-0028, 0061, 0079, 0080, 0082, 0083 ; `infra/modules/{agent-runtime,bff,frontend,vector-store}` ; `scripts/{env.sh,evaluate_agentcore.py}` ; `evaluate.py`, `call_api.py`, `deploy-prod.yml`. Non relus en détail : `infra/modules/{agentcore-gateway,rag-tools,observability,github-oidc}`, ADR-0071 à 0078 et 0084 à 0087 (hors décisions citées), `web/`.
- Analyseurs : checkov (527 réussis, 0 échec, 108 exceptions justifiées), tflint (vide), pip-audit (1 CVE acceptée, ADR-0085). Ils ne mesurent pas l'architecture et ne sont pas comptés ici.
- Doublons évités : la promotion sans étape candidate et l'absence de retour arrière automatique du Runtime relèvent aussi de 01/03 (comptés ici seulement comme facette de ARC-F8) ; l'échéance non propagée (ARC-F11) est renvoyée à 03/04 ; le contrat d'index (ARC-F10) recoupe MOD-F4 ; les noms réservés (ARC-F12) relèvent de 10 ; la session client sans liaison à une identité relève de la sécurité (02).
- Contexte respecté sans complaisance : la coexistence des deux architectures et le retrait différé sont des choix explicites (`docs/roadmap-agentcore.md:71`). ARC-F8 ne reproche pas ces choix. Il signale le risque concret qu'ils créent tant que la fin de transition dépend d'une date inconnue (retour de Bedrock) : l'automatisation vise le système qui n'est plus servi, et la phase finale est un *big bang*.
