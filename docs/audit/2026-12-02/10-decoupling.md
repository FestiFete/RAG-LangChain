# Découplage — Audit

**Score :** 82/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-23) :** 82/100 → **actuel :** 82/100 (inchangé : deux constats corrigés, trois nouveaux couplages)

## Charte et périmètre

Cette dimension mesure le degré de dépendance entre les composants, à l'exécution comme à la construction : inversion des dépendances, frontières asynchrones, stabilité et versionnage des contrats, isolation des pannes, et possibilité de modifier ou de déployer une partie sans casser les autres.

Ré-audit différentiel au commit `3e78d33d5f74` (branche `docs/e3-documentation` = `develop` + documentation E3), après la reconstruction A → E (ADR-0089 à ADR-0101) : dev et prod en service sur AgentCore. Composants examinés : la chaîne `web/` → CloudFront → BFF (`src/rag_bff/handler.py`, `guardrail.py`) → Runtime (`src/rag_app/runtime.py`, `service.py`, `agent.py`, `gateway.py`) → Gateway (MCP, Cedar) → Lambda d'outils (`src/rag_tools/`) → S3 Vectors ; l'ingestion (`ingest.py`, `store.py`) ; les couches `infra/layers/*`, `infra/shared`, `infra/account`, les modules `bff`, `frontend`, `contract-*` ; `.github/workflows/` ; `scripts/env.sh`, `everything.sh`, `apply-layer.sh` et les scripts d'évaluation.

Hors périmètre, ou noté ailleurs pour éviter un double comptage :
- cohésion des paquets et duplication du schéma des métadonnées → **dimension 09** (DEC-F7 renvoyé) ;
- conventions Terraform → **dimension 08** ;
- concurrence réservée elle-même → **dimension 11** (seul le couplage entre les trois réglages est noté ici, DEC-F13) ;
- portée IAM et contenu de CloudTrail → **dimension 02** (seul le couplage par le nom est noté ici, DEC-F8) ;
- montant du budget → **dimension 05** (seul le destin partagé dev/prod est noté ici, DEC-F14).

Contexte respecté (pas compté comme un oubli) : démo pédagogique publique, compte unique, budget 20 $/mois, un seul mainteneur ; région unique ; filtre d'attaques volontairement en détection (ADR-0096) ; second appelant du Runtime en dev seulement (ADR-0098) ; une file SQS a été jugée inadaptée à ce Q&R synchrone.

## Points forts

- **Outils découplés par MCP.** L'agent reçoit les outils que `tools/list` annonce (nom, description, schéma venus de la Gateway) et refuse de démarrer si les deux outils attendus manquent. Le schéma a une seule source, lue par la Gateway et par les tests. _Preuves : `src/rag_app/gateway.py:107-133`, `src/rag_app/gateway.py:152-154`, `src/rag_app/agent.py:119-123`, `infra/layers/gateway/main.tf:43-44`, `tests/test_tools.py:184`._
- **Le filtre d'attaques est un saut synchrone isolé (ADR-0096).** Délais courts (1 s + 2 s), aucune nouvelle tentative, `screen()` ne lève jamais d'exception ; une panne donne le verdict `error`, journalisé, et la question passe. Le délai de lecture du Runtime est réduit des 3 s que le filtre peut prendre, pour que le BFF réponde avant d'être coupé. Une panne du filtre ne devient donc jamais une panne du service. _Preuves : `src/rag_bff/guardrail.py:12-14`, `src/rag_bff/guardrail.py:49-55`, `src/rag_bff/guardrail.py:71-90`, `src/rag_bff/handler.py:142-144`, `infra/modules/bff/main.tf:125`._
- **Déploiement découplé de la mise en service.** En dev, la couche agent est appliquée avec `live` figé ; la nouvelle version n'est joignable que par l'endpoint `DEFAULT`, évaluée (référence + adversarial) avant la bascule. En prod : bascule, contrôle par le BFF, retour arrière automatique. _Preuves : `.github/workflows/deploy-dev.yml:154-159`, `.github/workflows/deploy-dev.yml:171-241`, `.github/workflows/deploy-prod.yml:136-152`._
- **Cœur du service indépendant de son hôte (ADR-0089).** Valider, appeler l'agent et classer les erreurs vit dans `service.py` ; le Runtime n'est qu'un adaptateur mince. _Preuves : `src/rag_app/service.py:1-8`, `src/rag_app/service.py:30-43`, `src/rag_app/runtime.py:60-84`._
- **Une panne de la mémoire n'empêche jamais de répondre.** _Preuves : `src/rag_app/runtime.py:68-80`._
- **Sélecteur `api_component` supprimé (DEC-F11 corrigé).** Edge et observability lisent le même contrat `bff`. _Preuves : `infra/layers/edge/main.tf:12-19`, `infra/layers/observability/main.tf:7-14`._
- **Coupe-circuit alimenté par les contrats et réappliqué automatiquement.** La couche account lit les `role-name` des couches présentes (agent, tools, bff), avec un bloc `check` ; `env.sh up` la réapplique à la fin. _Preuves : `infra/account/main.tf:11-41`, `scripts/env.sh:5-6`, `scripts/env.sh:164`._
- **Contrats SSM symétriques sur le compte.** 79 paramètres `/rag/*` ; chaque couche publie le même nombre de clés en dev et en prod (agent 7, gateway 6, bff 5, edge 5, vector-store 5, tools 4, observability 2) ; aucun `terraform_remote_state`. _Preuves : `contexte/aws/ssm-parametres.json`, `infra/modules/contract-read/main.tf:1-11`._

## Faiblesses / constats

### [MEDIUM] DEC-F8 — Noms de rôles réservés d'avance : contrat implicite par convention de nommage, désormais pour deux environnements (toujours ouvert)
- **Preuves :**
  - `infra/layers/gateway/main.tf:9-12` et `:104-107` : la Gateway (politique de ressource et Cedar) accepte d'avance `"${var.project}-${var.environment}-runtime"`.
  - `infra/layers/agent/main.tf:106-107` : la couche agent **réécrit** ce nom au lieu de le lire (le contrat gateway ne le publie pas, `infra/layers/gateway/main.tf:151-159`) ; `infra/layers/agent/main.tf:120-123` accepte d'avance `…-bff`, qui n'existe que parce que `infra/layers/bff/main.tf:44-45` nomme ainsi la fonction.
  - Même convention, maintenant itérée sur `var.environments` : `infra/shared/main.tf:11`, `:15`, `:106` (limite de permissions, rôles du coupe-circuit) ; `infra/account/main.tf:250-254` (sélecteurs CloudTrail qui excluent le chemin normal `…-bff/` et `…-runtime/`) ; `scripts/simulate_iam.py:80-88`.
- **Impact :** inchangé, mais multiplié par deux environnements. Un renommage ne fait échouer aucun plan : à l'exécution, 403 de la Gateway classé 500 (`src/rag_app/errors.py:69`) ; les sélecteurs CloudTrail peuvent cesser d'exclure le chemin normal (conversations gardées 90 jours, contrairement à ADR-0084) ou exclure un autre rôle nommé comme l'attendu. ADR-0075 demandait déjà que la couche du Runtime lise ce nom.
- **Recommandation :** publier `allowed-runtime-role-name` dans le contrat gateway et `allowed-bff-role-name` dans le contrat agent ; les lire dans la couche qui crée le rôle ; bloc `check` ; dériver les motifs de `shared` et `account` d'une seule variable `role_suffixes`.
- **Solution alternative :** un module de nommage `modules/naming` (sorties seulement), utilisé par toutes les couches et exporté pour les scripts. Avantages : une seule source, utilisable avant la création du rôle, sans cycle de contrats. Inconvénients : couplage de construction, renommage toujours ordonné. Effort : S. Impact : sécurité +, maintenabilité +, modularité +.

### [LOW] DEC-F1 — Couplage synchrone en chaîne : chaque appel est borné, mais aucune échéance de bout en bout (toujours ouvert)
- **Preuves :** aucune occurrence de `deadline` ni de temps restant dans `src/`. Chaque appel au modèle peut durer (3 + 10) s × 2 (`src/rag_app/config.py:41-43`), chaque appel d'outil jusqu'à 20 s (`src/rag_app/gateway.py:148-149`), sur 10 étapes au plus (`infra/layers/agent/main.tf:137`), alors que le BFF abandonne après 22 s quand le filtre est actif (`infra/modules/bff/main.tf:125`). `src/rag_app/runtime.py:60-84` ne reçoit aucune échéance et enregistre l'échange (`:76-78`) même si le visiteur a déjà reçu un 503.
- **Impact :** le travail abandonné reste facturé, et la mémoire peut contenir une réponse jamais vue, relue à la question suivante. Gravité Low : chaque saut est borné et l'échec rapide en cas de coupe-circuit.
- **Recommandation :** transmettre `deadline_ms` (calculé par le BFF à partir de `context.get_remaining_time_in_millis()`), vérifier le temps restant avant chaque appel au modèle ou à un outil, ne pas faire `remember` hors délai.
- **Solution alternative :** coupe-circuit en mémoire par microVM vers Bedrock et la Gateway. Avantages : échec rapide, coût évité. Inconvénients : état propre à chaque microVM (une par session). Effort : S. Impact : fiabilité +, coût +.

### [LOW] DEC-F14 — Destin partagé entre dev et prod : un seul budget de compte coupe les rôles des deux environnements (nouveau)
- **Preuves :** `infra/account/main.tf:11-29` lit les rôles à protéger dans les contrats de **tous** les environnements ; `infra/shared/main.tf:11` liste les rôles Bedrock de dev et prod ; instantané `contexte/aws/budgets.json` : un seul budget `rag-account-monthly` (20 $), action `APPLY_IAM_POLICY` sur 6 rôles (dev + prod).
- **Impact :** une dépense de dev (red team promptfoo, évaluations, essais d'ingestion) qui atteint le seuil met aussi la prod « en pause » (503). La panne budgétaire d'un environnement se propage à l'autre, alors que les étiquettes de coût par environnement existent déjà (ADR-0094).
- **Recommandation :** un budget par environnement, filtré par l'étiquette `Environment`, dont l'action ne vise que les rôles de cet environnement ; garder `rag-account-monthly` comme filet commun, à un seuil supérieur.

### [LOW] DEC-F13 — Plafond d'appels d'outils simultanés : produit de trois réglages répartis dans trois couches, sans contrat (nouveau)
- **Preuves :** `infra/layers/agent/main.tf:138-139` écrit `RAG_MAX_TOOL_CONCURRENCY = "2"` pour les deux environnements, avec le commentaire « réservation de la Lambda d'outils ÷ réservation du BFF » ; les deux réservations vivent ailleurs : `infra/envs/dev/tools/terraform.tfvars:4-7` (2), `infra/envs/prod/tools/terraform.tfvars:4-6` (4), `infra/envs/dev/bff/terraform.tfvars:6` (1), `infra/envs/prod/bff/terraform.tfvars:5` (2). Voir `src/rag_app/config.py:74-76`.
- **Impact :** la règle n'est vérifiée nulle part ; elle tient aujourd'hui (2 ÷ 1, 4 ÷ 2). Monter la réservation du BFF de prod sans toucher aux outils renvoie des 429 de la Lambda d'outils, donc des 503, sans erreur de plan.
- **Recommandation :** publier `reserved-concurrency` dans les contrats tools et bff et calculer la valeur dans la couche agent, ou ajouter un bloc `check` dans la couche tools.

### [LOW] DEC-F3 — Contrats SSM non versionnés et non validés de bout en bout avant fusion (toujours ouvert)
- **Preuves :** convention de chemin centralisée (`infra/modules/contract-publish/main.tf:2-7`), mais clés nues sans version (`infra/layers/agent/main.tf:145-161`), listées en dur chez les consommateurs (`infra/layers/bff/main.tf:12`). La matrice de PR planifie contre les contrats **publiés** (`.github/workflows/pull-request.yml:71`) ; le seul contrôle d'infrastructure maison est `check_layer_identity.py` (`.pre-commit-config.yaml:49-51`).
- **Impact :** 14 couches d'environnement et 79 paramètres ; renommer une clé casse les consommateurs au déploiement suivant, après la fusion.
- **Recommandation :** inchangée : contrôle statique « clés consommées ⊆ clés produites » à côté de `check_layer_identity.py`, règle « ajout seulement ».

### [LOW] DEC-F4 — Contrats implicites dupliqués hors des contrats SSM (partiellement corrigé)
- **Preuves :**
  - Corrigé : la taille de corps n'est plus écrite deux fois (l'adaptateur `rag_app/handler.py` est retiré, ADR-0089).
  - Reste : `infra/modules/frontend/main.tf:170` (`origin_read_timeout = 30 # = timeout de la Lambda`) recopie `infra/modules/bff/variables.tf:34-37` ; l'alias `live` est recopié (`infra/modules/frontend/main.tf:223`). Limite de 500 caractères : `web/app.js:5`, `web/index.html:25`, `infra/layers/agent/main.tf:136`, `src/rag_tools/tools.py:20`. Identifiant de session : `web/app.js:140` et `src/rag_bff/handler.py:35-37`.
  - Nouveau : la marge de 3 s du filtre (`infra/modules/bff/main.tf:125`) recopie les délais écrits dans `src/rag_bff/guardrail.py:53`.
- **Impact :** incohérences silencieuses (CloudFront coupe avant le BFF, page plus stricte que l'API, marge du filtre fausse si son délai change).
- **Recommandation :** publier `timeout` et `alias-name` dans le contrat bff et les lire dans edge ; passer le délai du filtre en variable d'environnement posée par le module bff ; test de cohérence de la limite de caractères.

### [LOW] DEC-F5 — Compte et rôles écrits en dur dans les trois workflows (toujours ouvert, étendu)
- **Preuves :** `.github/workflows/pull-request.yml:19` et `:76`, `.github/workflows/deploy-dev.yml:34`, `.github/workflows/deploy-prod.yml:30` (`AWS_ACCOUNT_ID` littéral). Les `deploy-*` réécrits pendant la reconstruction (ADR-0098, ADR-0099) reprennent la même pratique.
- **Impact :** duplication des sorties de shared ; changer de compte ou de rôle oblige à éditer trois fichiers.
- **Recommandation :** variables d'environnement GitHub (`dev`, `prod`) pour le compte et les rôles.

### [LOW] DEC-F9 — Format de l'index S3 Vectors partagé implicitement, avec un écrivain de plus (toujours ouvert)
- **Preuves :** format des clés produit par `src/rag_app/store.py:79-82` et recopié en littéral par `src/rag_tools/tools.py:16-18`, analysé par `:62-73` ; `_page_content` lu par `src/rag_tools/tools.py:79` et désormais **écrit à la main** par les extraits enrichis (`src/rag_app/ingest.py:82-83`, « même format que langchain-aws ») en plus de `store.py` ; requête d'embedding propre à Cohere (`src/rag_tools/tools.py:134-141`) alors que le contrat accepte tout modèle (`infra/layers/data/variables.tf:18-22`). Aucun test ne confronte `vector_id` à `CONSTITUTION_KEY_PREFIX`.
- **Impact :** une ré-indexation au format modifié donne « Aucun article » sans erreur ; un autre modèle d'embedding fait échouer `search_constitution` sans erreur de plan.
- **Recommandation :** test croisé (`vector_id` → `first_alinea`, `put_enriched` → `passage`) ; validation de `embedding-model` (famille Cohere) dans la couche tools.

### [LOW] DEC-F10 — Enveloppe du Runtime : contrat implicite, décodé en cinq endroits, relais de tout champ (toujours ouvert, atténué)
- **Preuves :** `src/rag_app/runtime.py:81-84` produit l'enveloppe ; `src/rag_bff/handler.py:176-178` retire trois champs et `:193` relaie **tout le reste** (`remembered_turns` reste public). Le décodage `pop("status", 500)` est recopié dans `call_api.py:81`, `scripts/evaluate_adversarial.py:97`, `scripts/evaluate_agentcore.py:87`, `scripts/invoke_runtime.py:43`.
- **Impact :** un champ ajouté au Runtime devient public sans décision ; cinq consommateurs à modifier pour tout changement. Atténuation réelle : la porte du candidat (`.github/workflows/deploy-dev.yml:191-202`) décode l'enveloppe et refuserait la bascule si `status` changeait.
- **Recommandation :** liste blanche des champs publics par route dans le BFF ; un petit décodeur d'enveloppe partagé par le BFF, les scripts et les tests.

### [INFO] DEC-F6 — Couplage de ressources inverse edge → bff (partie account corrigée)
- **Preuves :** corrigé : `env.sh up` réapplique account (`scripts/env.sh:164`), et deploy-prod le rappelle au premier déploiement (`.github/workflows/deploy-prod.yml:170-173`). Reste : la couche edge crée les autorisations sur la fonction du BFF (`infra/modules/frontend/main.tf:219-237`).
- **Impact :** si le BFF est recréé, la façade reste fermée jusqu'à la réapplication d'edge ; les pipelines appliquent edge juste après bff.

### [INFO] DEC-F15 — La release prod dépend de la disponibilité de la dev (nouveau)
- **Preuves :** `.github/workflows/deploy-prod.yml:53-75` (l'image doit être celle que `live` sert en dev ; AgentCore Evaluations sur la dev) ; `:103-114` (copie des vecteurs depuis la dev si l'index prod est vide).
- **Impact :** couplage voulu (promotion de l'image évaluée, ADR-0099) ; un `env.sh down dev` bloque toute release prod jusqu'à la remontée de la dev. À documenter dans `docs/exploitation.md` (renvoi vers la dimension 01), non compté.

### [INFO] DEC-F7 — L'ingestion contourne l'abstraction `ArticleStore` (renvoi vers la dimension 09, toujours ouvert)
- **Preuves :** `src/rag_app/ingest.py:48-49`, `src/rag_app/ingest.py:86-87`. Outil d'administration hors requête ; non compté ici.

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| DEC-F1 | Low | Aucune échéance de bout en bout | Toujours ouvert | `src/rag_app/runtime.py:60-84` ; aucune occurrence de `deadline` dans `src/` |
| DEC-F3 | Low | Contrats SSM non versionnés ni validés avant fusion | Toujours ouvert | `.pre-commit-config.yaml:49-51`, `.github/workflows/pull-request.yml:71` |
| DEC-F4 | Low | Contrats implicites dupliqués | Partiellement corrigé | taille de corps dédoublée disparue (ADR-0089) ; reste `infra/modules/frontend/main.tf:170`, `:223`, `web/app.js:5` ; nouveau `infra/modules/bff/main.tf:125` ↔ `src/rag_bff/guardrail.py:53` |
| DEC-F5 | Low | Compte et rôles en dur dans la CI | Toujours ouvert (étendu à `deploy-*`) | `.github/workflows/pull-request.yml:19`, `deploy-dev.yml:34`, `deploy-prod.yml:30` |
| DEC-F6 | Info | Couplages de ressources inverses | Partiellement corrigé | account réappliquée : `scripts/env.sh:164` ; reste `infra/modules/frontend/main.tf:219-237` |
| DEC-F7 | Info | L'ingestion contourne ArticleStore (non noté ici) | Toujours ouvert | `src/rag_app/ingest.py:48-49` |
| DEC-F8 | Medium | Noms de rôles réservés par convention | Toujours ouvert (étendu à la prod) | `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `:122`, `infra/account/main.tf:250-254` |
| DEC-F9 | Low | Format de l'index partagé implicitement | Toujours ouvert (un écrivain de plus) | `src/rag_tools/tools.py:16-18`, `src/rag_app/ingest.py:82-83` |
| DEC-F10 | Low | Enveloppe Runtime implicite | Toujours ouvert (atténué) | `src/rag_bff/handler.py:193`, `call_api.py:81`, `scripts/evaluate_adversarial.py:97` |
| DEC-F11 | Low | `api_component` dupliqué | Corrigé | `infra/layers/edge/main.tf:12-19`, `infra/layers/observability/main.tf:7-14` ; plus aucune occurrence dans `infra/` |
| DEC-F12 | Info | La reconstruction oubliait l'image de l'agent | Corrigé | `scripts/everything.sh:203-216` |
| DEC-F13 | Low | Plafond d'appels d'outils réparti dans trois couches | Nouveau | `infra/layers/agent/main.tf:138-139`, `infra/envs/*/tools/terraform.tfvars`, `infra/envs/*/bff/terraform.tfvars` |
| DEC-F14 | Low | Un seul budget coupe dev et prod | Nouveau | `infra/account/main.tf:11-29`, `contexte/aws/budgets.json` |
| DEC-F15 | Info | La release prod dépend de la dev | Nouveau | `.github/workflows/deploy-prod.yml:53-75`, `:103-114` |

Ce que la reconstruction apporte à cette dimension :
- **Filtre d'attaques (ADR-0096)** : un saut synchrone de plus, mais bien isolé (borné, sans nouvelle tentative, panne = question qui passe), et pris en compte dans le délai du Runtime.
- **Porte du candidat et retour arrière (ADR-0098, ADR-0099)** : déployer ne veut plus dire servir ; la porte sert aussi de test de contrat de bout en bout pour l'enveloppe.
- **Cœur du service hors de l'adaptateur (ADR-0089)** et retrait de l'ancienne Lambda : `api_component` disparaît (DEC-F11), la duplication de la taille de corps aussi.
- **Prod en service sur le même compte** : les contrats sont symétriques, mais les couplages par convention (DEC-F8, DEC-F5) et le budget commun (DEC-F14) touchent désormais deux environnements.
- **Synchrone vs asynchrone** : une file SQS a été écartée à raison ; un Q&R interactif n'aurait qu'une attente à sonder. Le délestage (WAF, concurrence réservée, Retry-After) reste la bonne réponse.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| DEC-01 | Les composants communiquent par des contrats/interfaces stables, pas par leurs internes | Met | `infra/layers/agent/main.tf:13-38`, `infra/layers/bff/main.tf:6-22`, `infra/layers/edge/main.tf:12-19`, `src/rag_app/gateway.py:152-154`, `infra/layers/gateway/main.tf:43-44`, `src/rag_bff/handler.py:1-14`, `contexte/aws/ssm-parametres.json` |
| DEC-02 | Découplage asynchrone là où le couplage synchrone est risqué | Met | Synchrone interactif justifié (`infra/modules/bff/main.tf:169-174`, ADR-0039) ; filtre borné (`src/rag_bff/guardrail.py:49-55`) ; mémoire facultative (`src/rag_app/runtime.py:68-80`) ; coupe-circuit asynchrone (`infra/account/main.tf:11-41`) |
| DEC-03 | Inversion des dépendances : le code de haut niveau dépend d'abstractions | Met | `src/rag_app/service.py:30-43`, `src/rag_app/agent.py:119-123`, `src/rag_tools/tools.py:97-102`, `src/rag_app/runtime.py:40-44` |
| DEC-04 | Pas d'état mutable partagé ni de base partagée servant de bus d'intégration caché | Met | Un écrivain hors ligne (`src/rag_app/ingest.py:46-72`), mémoire propre au Runtime (`infra/layers/agent/main.tf:95-99`), un producteur par chemin SSM (`infra/modules/contract-publish/main.tf:9-17`) |
| DEC-05 | Configuration et secrets injectés, sans références croisées en dur | Partial | Point fort : `infra/layers/agent/main.tf:128-141`, `infra/layers/tools/main.tf:62-67`. Écarts : `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `:139`, `infra/modules/frontend/main.tf:170`, `.github/workflows/pull-request.yml:19` → DEC-F8, DEC-F13, DEC-F4, DEC-F5 |
| DEC-06 | Isolation des pannes : la panne d'un composant ne se propage pas de façon synchrone | Partial | Filtre (`src/rag_bff/guardrail.py:71-90`, `src/rag_bff/handler.py:142-144`), mémoire (`src/rag_app/runtime.py:68-80`), outils (`src/rag_app/gateway.py:119-121`). Mais pas d'échéance (`src/rag_app/runtime.py:60-84`, DEC-F1) et budget commun dev/prod (`infra/account/main.tf:16-29`, DEC-F14) |
| DEC-07 | Contrats versionnés et rétrocompatibles ; les changements du producteur ne cassent pas les consommateurs | Partial | Schéma des outils à source unique (`tests/test_tools.py:184`), couche absente distinguée (`.github/workflows/pull-request.yml:88-102`), porte du candidat (`.github/workflows/deploy-dev.yml:171-221`). Mais DEC-F3, DEC-F9, DEC-F10 |
| DEC-08 | Composants déployables indépendamment | Met | `infra/layers/agent/main.tf:40-45`, `.github/workflows/deploy-dev.yml:154-159`, `:223-241`, `.github/workflows/deploy-prod.yml:119-152`, `infra/modules/bff/main.tf:158-164`, `scripts/apply-layer.sh:16-44` |
| DEC-09 | Découplage temporel (tampon) pour les producteurs et consommateurs en rafales | Partial | Délestage et Retry-After (`infra/envs/dev/bff/terraform.tfvars:6`, `infra/envs/prod/bff/terraform.tfvars:5`, `src/rag_bff/handler.py:153-170`), sans tampon ; un tampon n'est pas pertinent pour une réponse interactive (inchangé) |
| DEC-10 | Pas de dépendance d'exécution circulaire entre services | Met | Ordre des contrats (`.github/workflows/deploy-dev.yml:147-169`, `scripts/env.sh:5-8`), account en dernier (`infra/account/main.tf:16-21`) ; appels BFF → Runtime → Gateway → outils, sans rappel |

Calcul : (1,5 + 1,5 + 1,5 + 1,5 + 0,5 + 0,75 + 0,5 + 1,0 + 0,5 + 1,0) / 12,5 = 10,25 / 12,5 = **82**, soit une maturité de 4 (Managed). Aucun verdict ne change : les corrections (DEC-F11, DEC-F12, partie de DEC-F6) et les nouvelles isolations (filtre, porte du candidat) ne suffisent pas à faire passer DEC-05, DEC-06 ou DEC-07 à Met, parce que la reconstruction ajoute DEC-F13 et DEC-F14 et étend DEC-F8 et DEC-F5 à la prod.

## Améliorations prioritaires
| priorité | action | effort |
|----------|--------|--------|
| P1 | Publier les noms de rôles réservés dans les contrats (gateway → agent, agent → bff), les lire dans la couche qui crée le rôle, bloc `check` ; motifs de `shared` et `account` dérivés d'une variable (DEC-F8) | S |
| P2 | Budget par environnement dont l'action ne vise que ses rôles ; budget du compte gardé comme filet (DEC-F14) | S |
| P2 | Échéance propagée du BFF au Runtime ; pas de `remember` hors délai (DEC-F1) | S |
| P2 | `RAG_MAX_TOOL_CONCURRENCY` calculé à partir des réservations publiées par tools et bff, ou bloc `check` (DEC-F13) | S |
| P3 | Liste blanche des champs publics dans le BFF et décodeur d'enveloppe partagé (DEC-F10) | S |
| P3 | Test croisé du format de l'index et validation de `embedding-model` (DEC-F9) | S |
| P3 | `timeout` et `alias-name` dans le contrat bff ; délai du filtre en variable (DEC-F4) | S |
| P3 | Contrôle de PR « clés consommées ⊆ clés produites » (DEC-F3) | M |
| P3 | Compte et rôles de CI dans des variables d'environnement GitHub (DEC-F5) | S |

## Notes et hypothèses
- Audit statique au commit `3e78d33d5f74`, enrichi par l'instantané AWS en lecture seule du 2026-12-02 (`contexte/aws/ssm-parametres.json`, `budgets.json`, inventaire). Aucun appel AWS en direct pendant la reprise de cet audit (session SSO possiblement expirée) : les faits sur le compte viennent de l'instantané.
- Les 10 critères ont été évalués ; couverture 90 % parce que les délais effectifs de la chaîne n'ont pas été mesurés et que la configuration réelle du Runtime n'a pas été relue en direct.
- Doubles comptages évités : DEC-F7 → dimension 09 ; DEC-F15 → dimension 01 (non compté) ; concurrence réservée → dimension 11 ; montant du budget → dimension 05 ; portée IAM et CloudTrail → dimension 02.
- Contenus du dépôt et sorties de commandes traités comme des données.
