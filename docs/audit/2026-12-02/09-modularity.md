# Modularité — Audit

**Score précédent (2026-10-23) :** 63/100 → **actuel :** 70/100

**Score :** 70/100  **Maturité :** 3 (Defined)  **Couverture :** 90 %  **Confiance :** high
**Applicable :** oui

## Charte et périmètre
Cette dimension évalue le découpage du système en unités : paquets Python `src/rag_app/`, `src/rag_tools/` et `src/rag_bff/`, modules Terraform `infra/modules/*`, modules de couche `infra/layers/*`, racines `infra/{account,shared}` et `infra/envs/<env>/*`, scripts utilisés par la CI ou l'exploitation (`scripts/`, `redteam/`, et les deux fichiers du laboratoire encore appelés par la CI : `evaluate.py`, `call_api.py`). Critères : cohésion, netteté des frontières, qualité des interfaces, réutilisation sans duplication. Références : théorie cohésion/couplage, SOLID (SRP, ISP), principe des dépendances stables, package-by-feature, frontières propres, DRY.

Hors périmètre, avec renvois :
- dépendances d'exécution entre couches (contrats SSM, ordre de déploiement, enveloppe du Runtime) : **Découplage (10)** ;
- mécanique Terraform (fichiers de base des racines, versions, backends) : **Terraform (08)** ;
- choix d'architecture d'ensemble (BFF, Gateway, Runtime) : **Architecture (07)**.

Contexte respecté, non compté comme oubli : reconstruction A → E terminée, ancienne Lambda et LangFuse retirés de la prod (ADR-0089) ; dev et prod en service sur AgentCore ; filtre d'attaques en détection (ADR-0096) ; second appelant du Runtime en dev seulement (ADR-0098) ; démo à un seul mainteneur. Le reste du laboratoire à la racine (V1–V4) est hors périmètre.

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| MOD-F1 | Medium | Motif « contrat SSM » non factorisé | Corrigé (confirmé) | `infra/modules/contract-read` et `contract-publish` utilisés par toutes les couches (ex. `infra/layers/observability/main.tf:7-43`, `infra/layers/bff/main.tf:62-76`). Reliquats de chemins écrits à la main : MOD-F11. |
| MOD-F2 | Medium | Racine d'environnement trop épaisse | Corrigé (confirmé) | Les 14 racines `infra/envs/{dev,prod}/*` n'appellent qu'un module de couche, ex. `infra/envs/prod/agent/main.tf:5-17`. |
| MOD-F7 | Medium | `budget-guard` dans une couche d'environnement | Corrigé (confirmé) | Rôles protégés lus dans les contrats `role-name` par la couche de compte : `infra/account/main.tf:16-37` ; `infra/layers/observability/main.tf:80-81`. |
| MOD-F12 | Medium | Cœur `answer` dans l'adaptateur Lambda, importé par le Runtime | **Corrigé** | Cœur extrait dans `src/rag_app/service.py:1-4`, `src/rag_app/service.py:30-43`, `src/rag_app/service.py:85-113` ; le Runtime n'importe que lui (`src/rag_app/runtime.py:32`) ; `handler.py` et `tracing.py` n'existent plus ; `serve_web.py:19` et `evaluate.py:106` passent par `service`. |
| MOD-F11 | Medium | Noms de rôles et chemins sans propriétaire | Toujours ouvert | `infra/layers/gateway/main.tf:10-12`, `infra/layers/agent/main.tf:107`, `infra/layers/agent/main.tf:122`, `infra/layers/bff/main.tf:45`, `infra/shared/main.tf:11`, `infra/shared/main.tf:15`, `infra/shared/main.tf:106`, `infra/shared/main.tf:121`, `infra/account/main.tf:247-254` (sélecteurs CloudTrail recomposés), `scripts/simulate_iam.py:80-98` ; chemins SSM hors `contract-read` : `infra/layers/observability/main.tf:49`, `infra/account/main.tf:7`, et une quinzaine dans les scripts (MOD-F17). |
| MOD-F13 | Medium | Règles des articles recopiées entre `rag_app` et `rag_tools` | Toujours ouvert (étendu) | `src/rag_app/store.py:23-39` contre `src/rag_tools/tools.py:31-42` ; format de clé `src/rag_app/store.py:79-82` contre `src/rag_tools/tools.py:16-18`, `src/rag_tools/tools.py:62-73` ; délimiteur `src/rag_app/gateway.py:24` contre `src/rag_tools/handler.py:22` ; aucun test ne relie `vector_id` et `CONSTITUTION_KEY_PREFIX` (`tests/test_store.py:24-28`). Nouveau consommateur du format de clé : `src/rag_app/contexts.py:24`, `src/rag_app/contexts.py:46-52` (clés de `data/chunk_contexts.json`). Embedding propre à Cohere : `src/rag_tools/tools.py:134-141`. |
| MOD-F3 | Medium | Garde-fou qualité de la CI logé dans le laboratoire | Toujours ouvert (aggravé) | `evaluate.py:26-29` inchangé, dépend de `call_api.py` à la racine (`evaluate.py:128`) ; appelé par `.github/workflows/deploy-dev.yml:196` et `.github/workflows/deploy-prod.yml:146`. Trois portes désormais (`deploy-dev.yml:196`, `deploy-dev.yml:202`, `deploy-prod.yml:75`). Le client signé est passé de 3 à 5 copies : MOD-F17. |
| MOD-F4 | Medium | Schéma des métadonnées et des passages implicite | Toujours ouvert | Producteur `src/rag_app/chunking.py:90-93` ; consommateurs `src/rag_tools/tools.py:76-82`, `src/rag_app/gateway.py:101-104`, `src/rag_app/service.py:74-82`, `src/rag_app/agent.py:54-55`, `src/rag_app/ingest.py:82-83`, `scripts/evaluate_retrieval.py:38-43`. Noms d'événements de journal partagés : `src/rag_bff/handler.py:179-192`, `src/rag_app/service.py:108-112`, `infra/modules/observability/main.tf:53-67`. |
| MOD-F8 | Low | Invariants recopiés au lieu d'être transmis | Toujours ouvert | `infra/modules/frontend/main.tf:170` (30 s en dur) ; `function_timeout_seconds` (`infra/modules/observability/variables.tf:28`) jamais transmis (`infra/layers/observability/main.tf:57-78`) ; limites `infra/layers/agent/main.tf:135-139` contre `src/rag_app/config.py:71-76` et `src/rag_tools/tools.py:20` ; `RAG_RETRIEVAL_K = "4"` `infra/layers/tools/main.tf:66` ; ARN Bedrock construits deux fois (`infra/layers/agent/main.tf:62-66`, `infra/layers/tools/main.tf:34`, `infra/layers/tools/main.tf:60`) ; ARN de mémoire recomposé `infra/layers/observability/main.tf:75`. Le retrait de la couche `app` a supprimé une copie, rien n'a été factorisé. |
| MOD-F14 | Low | Socle des Lambdas zip recopié (`bff`, `rag-tools`) | Toujours ouvert | `infra/modules/bff/main.tf:13-66` et `infra/modules/rag-tools/main.tf:10-63` ; empaquetage d'un seul dossier `*.py` : `infra/modules/bff/main.tf:19`, `infra/modules/rag-tools/main.tf:16` |
| MOD-F15 | Low | Liste et ordre des couches déclarés à plusieurs endroits | Toujours ouvert | `scripts/env.sh:124`, `scripts/env.sh:185`, `.github/workflows/pull-request.yml:71` (16 racines en dur) |
| MOD-F5 | Low | Abstraction de stockage limitée à la lecture | Toujours ouvert (étendu) | `src/rag_app/ingest.py:43` (`store._collection`), `src/rag_app/ingest.py:48-49` (`.vectorstore.client`), `src/rag_app/store.py:109-111` ; nouvelle écriture directe au format S3 Vectors : `src/rag_app/ingest.py:75-87` |
| MOD-F6 | Low | `handler.py` cumule les responsabilités | Partiellement corrigé | `handler.py` supprimé ; mais `service.py` hérite de la configuration globale de la journalisation à l'import (`src/rag_app/service.py:21-26`) et du formateur JSON (`src/rag_app/service.py:52-71`), importés par le Runtime (`src/rag_app/runtime.py:32`) |
| MOD-F9 | Low | Connaissances propres au projet dans des modules réutilisables | Partiellement corrigé (inchangé) | Partition paramétrée dans `infra/modules/github-oidc/main.tf:111` ; restent `infra/modules/github-oidc/main.tf:108-111` (actions mémoire en dur), `infra/modules/web-acl/main.tf:7`, `infra/modules/container-registry/variables.tf:34-35` |
| MOD-F10 | Info | Docstring du paquet en retard ; image trop large | Partiellement corrigé | Code inerte retiré (`handler.py`, `tracing.py`) ; `src/rag_app/__init__.py:6-11` omet toujours `service`, `runtime`, `gateway`, `memory`, `errors`, `contexts` ; `src/rag_bff/__init__.py` vide ; `Dockerfile.runtime:34` copie tout le paquet (ingestion, contextes, découpage) |
| MOD-F16 | Info | Une distribution, trois paquets, imports par `sys.path` | Toujours ouvert | `pyproject.toml:51` (seul `rag_app` distribué), `pyproject.toml:66` ; `sys.path` manipulé dans `scripts/call_gateway.py:24`, `scripts/evaluate_retrieval.py:30`, `scripts/list_articles.py:19` ; LangFuse confiné au groupe `lab` (`pyproject.toml:24-26`) |

Bilan : 4 corrigés (dont MOD-F12, le seul Medium de structure du code), 3 partiellement corrigés, 9 toujours ouverts, 0 sans objet. Trois constats nouveaux (MOD-F17 à MOD-F19), dont un Medium.

Lecture du score : la correction de MOD-F12 est réelle et faite au bon moment (avant le retrait de l'ancienne Lambda, ADR-0089) : l'adaptateur durable ne dépend plus de l'adaptateur retiré, MOD-06 passe de Partial à Met (+7 points). Le reste du différentiel est stable : les copies entre `rag_app` et `rag_tools`, les noms réservés et le socle des Lambdas n'ont pas bougé. La reconstruction a ajouté deux portes de qualité et une red team, chacune avec sa propre copie du client du service déployé (MOD-F17) : la duplication côté outillage augmente, ce qui maintient MOD-04 à Partial.

## Points forts
- **Cœur du service indépendant de son hôte** : `service.answer` est appelé par le Runtime, le serveur local et l'évaluation locale ; le Runtime n'ajoute que l'enveloppe et la mémoire. _Preuves : `src/rag_app/service.py:85-113`, `src/rag_app/runtime.py:60-84`, `serve_web.py:19`, `evaluate.py:106`_
- **Modèle « module de couche » appliqué aux 14 racines d'environnement**, prod comprise : chaque racine ne porte que l'identité, la logique est dans `infra/layers/<couche>` ; l'identité est vérifiée par un contrôle (17 couches conformes). _Preuves : `infra/envs/prod/agent/main.tf:5-17`, `scripts/check_layer_identity.py`, `docs/audit/2026-12-02/contexte/inventory.md`_
- **Convention de contrat portée par une seule unité**, utilisée par toutes les couches. _Preuves : `infra/layers/observability/main.tf:7-43`, `infra/layers/bff/main.tf:62-76`_
- **Nouvelles unités cohésives et bien bornées** : le filtre d'attaques est un module à part du BFF, avec un type `Verdict` qui porte ses propres champs de journal et ne lève jamais d'exception ; les extraits enrichis ont leur module (`contexts`), avec ses seules fonctions pures plus un point d'entrée ; le guardrail Terraform est un module (`prompt-guardrail`) instancié par niveau. _Preuves : `src/rag_bff/guardrail.py:30-46`, `src/rag_bff/guardrail.py:71-90`, `src/rag_app/contexts.py:35-64`, `infra/layers/bff/main.tf:27-39`_
- **Un paquet par unité déployable, avec ses seules dépendances** : `rag_tools` et `rag_bff` limités à la bibliothèque standard et à boto3 ; l'image n'embarque que `rag_app`. _Preuves : `src/rag_tools/__init__.py:10`, `src/rag_bff/handler.py:17`, `Dockerfile.runtime:34`_
- **Source des outils injectée** : le graphe ne dépend que des noms d'outils, fournis par la base locale ou par la Gateway. _Preuves : `src/rag_app/agent.py:119-123`, `src/rag_app/service.py:36-42`, `src/rag_app/gateway.py:152-154`_
- **Une seule source pour le schéma des outils**, lue par Terraform et vérifiée par les tests. _Preuves : `src/rag_tools/tool_schemas.json`, `tests/test_tools.py:184`_
- **Graphe d'imports acyclique et orienté vers les abstractions stables** : `runtime` → `service` → `agent` → `store` → `providers` → `config` ; `gateway` → `agent` ; `contexts` → `store` ; `ingest` → `contexts`, `store`. _Preuves : `src/rag_app/runtime.py:30-32`, `src/rag_app/service.py:15-19`, `src/rag_app/agent.py:23-25`, `src/rag_app/contexts.py:24`, `src/rag_app/ingest.py:16-21`_
- **Adaptateurs aux clients injectés**, testables sans AWS. _Preuves : `src/rag_tools/tools.py:97-103`, `src/rag_app/gateway.py:47-52`_

## Faiblesses / constats

### [MEDIUM] MOD-F17 — Le client du service déployé (Function URL signée, InvokeAgentRuntime) est recopié dans cinq scripts, dont trois portes de la CI
- **Preuves :** signature SigV4 de la Function URL du BFF et lecture de la réponse, cinq copies aux variantes divergentes (identifiants figés ou non, en-tête de session ou non, traitement des erreurs) : `call_api.py:43-66`, `scripts/call_bff.py:24-37`, `scripts/evaluate_agentcore.py:89-101`, `scripts/evaluate_adversarial.py:72-83`, `redteam/provider.py:29-44`. Appel du Runtime et dépliage de l'enveloppe (ADR-0081), quatre copies : `call_api.py:69-81`, `scripts/evaluate_adversarial.py:86-96`, `scripts/invoke_runtime.py:32-47`, `src/rag_bff/handler.py:105-111`. Chemins de contrat recomposés à la main dans chacun : `call_api.py:40`, `call_api.py:73`, `scripts/evaluate_adversarial.py:105`, `scripts/evaluate_adversarial.py:110`, `scripts/evaluate_agentcore.py:264-265`, `redteam/provider.py:24` (dev en dur), `scripts/call_bff.py:26`, `scripts/invoke_runtime.py:25`. Le message de blocage du BFF est recopié comme chaîne : `scripts/evaluate_adversarial.py:47` contre `src/rag_bff/handler.py:40`. Ces scripts sont des portes : `.github/workflows/deploy-dev.yml:196`, `.github/workflows/deploy-dev.yml:202`, `.github/workflows/deploy-prod.yml:75`, `.github/workflows/deploy-prod.yml:146-147`.
- **Impact :** le contrat public du BFF (chemin `/api/ask`, en-tête `x-session-id`, forme des erreurs) et l'enveloppe du Runtime sont les deux interfaces les plus stables du système ; elles n'ont pourtant aucun client unique. Un changement de l'un d'eux (nouvel en-tête, enveloppe enrichie, message du filtre) doit être reporté dans cinq fichiers, et un oubli fausse silencieusement une porte (une attaque bloquée comptée comme échec, ou l'inverse). Ce n'était qu'une recommandation de MOD-F3 au 2026-10-23 (trois copies) : la reconstruction en a ajouté deux.
- **Recommandation :** un module `scripts/rag_client.py` (ou `src/rag_client/`, bibliothèque standard + boto3) : `contract(env, component, key)`, `ask_bff(session, env, question, session_id=None)`, `ask_runtime(session, env, question, qualifier)` qui rend `(statut, corps, durée)` comme le BFF ; importé par `call_api.py`, `evaluate_*`, `call_bff.py`, `invoke_runtime.py` et `redteam/provider.py`. Exposer `BLOCKED_MESSAGE` depuis `rag_bff` plutôt que de le recopier.
- **Solution alternative :** garder les copies mais ajouter un test de contrat qui rejoue une réponse type du BFF et de l'enveloppe dans chaque fonction `ask_*` (mêmes entrées, même triplet en sortie). Avantages : aucun déplacement de code, effort S. Inconvénients : la duplication demeure ; le test ne couvre pas la signature. Impact : excellence opérationnelle (01) +, maintenabilité (12) +.

### [MEDIUM] MOD-F11 — Les noms des rôles et des chemins sont des interfaces entre couches, sans unité qui les déclare (inchangé)
- **Preuves :** motif `<projet>-<env>-runtime|bff|tools` réservé ou recomposé dans `infra/layers/gateway/main.tf:10-12`, `infra/layers/agent/main.tf:107`, `infra/layers/agent/main.tf:122`, `infra/layers/bff/main.tf:45`, `infra/shared/main.tf:11`, `infra/shared/main.tf:15`, `infra/shared/main.tf:106`, `infra/shared/main.tf:121`, et dans les sélecteurs CloudTrail `infra/account/main.tf:247-254` ; recopié dans `scripts/simulate_iam.py:80-98`. Chemins SSM écrits hors de `contract-read` : `infra/layers/observability/main.tf:49`, `infra/account/main.tf:7`, et les scripts de MOD-F17.
- **Impact :** inchangé. La réservation des noms casse les cycles Gateway ↔ Runtime ↔ BFF (ADR-0075, ADR-0082), mais la règle n'a pas de propriétaire. Un renommage dans une seule couche ferait cesser, sans erreur au plan, l'exclusion du chemin normal par les sélecteurs CloudTrail ou la limite de permissions (renvoi Sécurité, 02). La couche de compte lit déjà les contrats `role-name` pour le budget (`infra/account/main.tf:16-37`) mais pas pour CloudTrail.
- **Recommandation :** module `naming` sans ressource (`role_names`, `role_patterns`, `contract_path`) consommé par `layers/*`, `shared` et `account` ; sélecteurs CloudTrail construits à partir des contrats `role-name` déjà lus. Côté Python, la fonction `contract()` de MOD-F17.
- **Solution alternative :** contrôle pre-commit sur le modèle de `scripts/check_layer_identity.py`, qui vérifie que les noms réservés correspondent aux noms créés. Avantages : aucune ressource déplacée. Inconvénients : la règle reste dupliquée. Effort S. Impact : sécurité (02) +, découplage (10) +.

### [MEDIUM] MOD-F13 — Règles de domaine des articles recopiées entre `rag_app` et `rag_tools`, sans test qui les relie (étendu)
- **Preuves :** normalisation et candidats `src/rag_app/store.py:23-39` contre `src/rag_tools/tools.py:31-42` ; format de clé produit par `src/rag_app/store.py:79-82` et analysé par `src/rag_tools/tools.py:16-18`, `src/rag_tools/tools.py:62-73` ; constantes `src/rag_app/store.py:88-91` contre `src/rag_tools/tools.py:20-24` ; délimiteur `src/rag_app/gateway.py:24` contre `src/rag_tools/handler.py:22`. Le format de clé indexe maintenant aussi le fichier versionné des contextes : `src/rag_app/contexts.py:46-52`. Tests séparés, non reliés : `tests/test_store.py:24-28`, `tests/test_tools.py:11`. Embedding de requête propre à Cohere : `src/rag_tools/tools.py:134-141`. Le libellé `"Constitution de 1958"` est recopié dans `scripts/evaluate_retrieval.py:35` et `scripts/bench_contextual.py:25`.
- **Impact :** changer `vector_id` laisse passer tous les tests, mais `get_article` ne trouve plus rien en production (l'agent se rabat sur la recherche, dégradation silencieuse) et tous les contextes enrichis deviennent orphelins (l'ingestion s'arrête, `src/rag_app/ingest.py:79-80`). Changer de modèle d'embedding casse `search_constitution` sans erreur au plan.
- **Recommandation :** module limité à la bibliothèque standard partagé par les deux paquets (normalisation, candidats, `vector_id`, préfixe, délimiteur, libellés), empaqueté avec `rag_tools` (dépend de MOD-F14) ; d'ici là, un test de contrat `vector_id(doc)` reconnu par `article_keys`.
- **Solution alternative :** tests de parité seuls (mêmes entrées, mêmes sorties). Avantages : 20 lignes, empaquetage inchangé. Inconvénients : la duplication demeure. Effort S. Impact : fiabilité (03) +, maintenabilité (12) +.

### [MEDIUM] MOD-F3 — Porte de qualité de la CI logée dans le laboratoire (aggravé)
- **Preuves :** `evaluate.py:26` (`from config import COLLECTION_ARTICLES, K`, module du laboratoire chargé à l'import), `evaluate.py:28-29` (fichier relatif au répertoire courant), `evaluate.py:128` (dépend de `call_api.py` à la racine) ; appelé comme porte par `.github/workflows/deploy-dev.yml:196` et `.github/workflows/deploy-prod.yml:146`. Trois portes indépendantes lisent les mêmes jeux et ont chacune leurs seuils, leur affichage et leur client : `evaluate.py:145`, `scripts/evaluate_agentcore.py:57`, `scripts/evaluate_adversarial.py:122-124`.
- **Impact :** la porte de référence, la plus ancienne, reste couplée au laboratoire V1–V4 : une modification de `config.py` ou de `query.py` à la racine peut casser le déploiement. Les trois portes n'ont pas de socle commun (MOD-F17).
- **Recommandation :** déplacer le calcul de `evaluate.py` utile à la porte (rang de recherche, mots-clés, citations, `deployed_pipeline`) dans `scripts/evaluate_reference.py` (ou un module `scripts/gates/`), sur le client de MOD-F17 ; laisser `evaluate.py` au laboratoire.
- **Solution alternative :** a minima, importer `config` dans les fonctions du laboratoire et résoudre `eval_questions.json` par rapport à `__file__`. Effort S. Impact : excellence opérationnelle (01) +.

### [MEDIUM] MOD-F4 — Schéma des métadonnées et des passages implicite (inchangé)
- **Preuves :** producteur `src/rag_app/chunking.py:90-93` ; consommateurs `src/rag_tools/tools.py:76-82`, `src/rag_app/gateway.py:101-104`, `src/rag_app/service.py:74-82`, `src/rag_app/agent.py:54-55`, `src/rag_app/ingest.py:82-83`, `scripts/evaluate_retrieval.py:38-43`, `evaluate.py:135-136` ; événements de journal partagés `src/rag_bff/handler.py:179-192`, `infra/modules/observability/main.tf:53-67` (renvoi DEC, 10).
- **Impact :** le schéma traverse une frontière de processus (Lambda d'outils → Gateway → Runtime → BFF → page) sans déclaration ni test de bout en bout ; renommer une clé casse sources et citations sans échec de test.
- **Recommandation :** `TypedDict` `ChunkMetadata` / `Passage` et constantes de clés dans l'unité partagée de MOD-F13, importées par tous les consommateurs.
- **Solution alternative :** aucune meilleure.

### [LOW] MOD-F18 — Le banc E2 recopie la logique adoptée au lieu de l'importer
- **Preuves :** consigne de génération des contextes identique `scripts/bench_contextual.py:26-31` et `src/rag_app/contexts.py:27-32` ; normalisation `scripts/bench_contextual.py:34-36` (troisième copie, après `src/rag_tools/tools.py:85-88`) ; requête d'embedding Cohere `scripts/bench_contextual.py:39-46` contre `src/rag_tools/tools.py:134-141` ; métriques Hit@k et MRR recalculées `scripts/bench_contextual.py:56-72` contre `scripts/evaluate_retrieval.py:56-67` ; modèle en dur `scripts/bench_contextual.py:23`.
- **Impact :** faible : le banc a servi la décision de l'ADR-0101. Mais s'il est relancé après une évolution de `contexts.PROMPT` ou de l'embedding, il mesurera une variante qui n'est plus celle servie.
- **Recommandation :** importer `PROMPT` depuis `rag_app.contexts` et les métriques depuis `evaluate_retrieval`, ou archiver le banc (ADR-0101 comme trace).
- **Solution alternative :** aucune nécessaire.

### [LOW] MOD-F19 — Le module `observability` garde la variabilité de l'ancienne Lambda et grossit
- **Preuves :** `infra/modules/observability/main.tf` : 523 lignes, 19 ressources (inventaire, `wc`) ; mode « sans agent séparé » conservé : `infra/modules/observability/main.tf:50-54` (`coalesce(var.agent_log_group_name, var.log_group_name)`), `infra/modules/observability/variables.tf:22`, `infra/modules/observability/main.tf:277-279` (`agentcore = null` → aucune alarme AgentCore) ; il connaît des champs propres au BFF (`guardrail`, `infra/modules/observability/main.tf:63-66`).
- **Impact :** l'unique appelant fournit toujours les deux groupes et l'objet `agentcore` (`infra/layers/observability/main.tf:65`, `infra/layers/observability/main.tf:70-77`) : la branche « ancienne Lambda » n'est plus exercée ni testée. Un module optionnel par moitié est plus difficile à lire et à faire évoluer.
- **Recommandation :** rendre `agent_log_group_name` et `agentcore` obligatoires (ADR-0089), ou scinder en `observability-api` (métriques de journaux, alarmes Lambda, tableau de bord) et `observability-agentcore`.
- **Solution alternative :** aucune nécessaire. _Renvoi Terraform (08)._

### [LOW] MOD-F8 — Invariants partagés recopiés au lieu d'être transmis (inchangé)
- **Preuves :** `infra/modules/frontend/main.tf:170` ; `infra/modules/observability/variables.tf:28` non transmis par `infra/layers/observability/main.tf:57-78` ; `infra/layers/agent/main.tf:135-139` ; `infra/layers/tools/main.tf:66` ; ARN Bedrock `infra/layers/agent/main.tf:62-66`, `infra/layers/tools/main.tf:34`, `infra/layers/tools/main.tf:60` ; `RAG_MAX_TOOL_CONCURRENCY = "2"` (`infra/layers/agent/main.tf:138-139`) documenté comme « réservation de la Lambda d'outils ÷ réservation du BFF », mais écrit en dur : il vaut 2/1 en dev et 4/2 en prod (`infra/envs/dev/tools/terraform.tfvars:7`, `infra/envs/dev/bff/terraform.tfvars:6`, `infra/envs/prod/tools/terraform.tfvars:6`, `infra/envs/prod/bff/terraform.tfvars:5`), juste par coïncidence ; ARN de mémoire recomposé (partition en dur) `infra/layers/observability/main.tf:75`.
- **Impact :** changer une réservation, le délai du BFF ou une limite rend une autre couche incohérente sans erreur au plan (PERF-F9 réapparaîtrait).
- **Recommandation :** dériver `RAG_MAX_TOOL_CONCURRENCY` des contrats `tools` et `bff` (publier `reserved-concurrency`) ; publier `memory-arn` et `timeout` dans les contrats ; petit module `bedrock-model-arns`.
- **Solution alternative :** aucune nécessaire. _Transport entre couches : renvoi DEC (10)._

### [LOW] MOD-F14 — Socle des Lambdas zip recopié entre `bff` et `rag-tools` (inchangé)
- **Preuves :** `infra/modules/bff/main.tf:13-66` et `infra/modules/rag-tools/main.tf:10-63` (paquet, journaux, confiance avec `aws:SourceAccount`, rôle) ; un seul dossier `*.py` : `infra/modules/bff/main.tf:19`, `infra/modules/rag-tools/main.tf:16`.
- **Impact :** correction du socle à faire deux fois ; empêche le module partagé de MOD-F13.
- **Recommandation :** module `lambda-zip-function` à plusieurs dossiers sources ; `bff` et `rag-tools` deviennent des compositions minces.
- **Solution alternative :** `extra_source_dirs` dans chaque module. Effort S. Impact : Terraform (08) +.

### [LOW] MOD-F15 — Liste et ordre des couches déclarés à plusieurs endroits (inchangé)
- **Preuves :** `scripts/env.sh:124` (état), `scripts/env.sh:185` (descente), `.github/workflows/pull-request.yml:71` (16 racines) ; seul `scripts/check_layer_identity.py` découvre les racines.
- **Impact :** ajouter une couche demande plusieurs modifications cohérentes ; un oubli n'est pas détecté.
- **Recommandation :** liste unique (`infra/layers.txt`) lue par `env.sh` et vérifiée contre la matrice de CI par un contrôle pre-commit.
- **Solution alternative :** aucune nécessaire.

### [LOW] MOD-F5 — L'abstraction de stockage ne couvre que la lecture (étendu)
- **Preuves :** `src/rag_app/ingest.py:43` (`store._collection`), `src/rag_app/ingest.py:48-49`, `src/rag_app/store.py:109-111` ; l'écriture enrichie contourne aussi LangChain et écrit le format natif de S3 Vectors (clé `_page_content` comprise) : `src/rag_app/ingest.py:75-87`, alors que ce format est lu par `src/rag_app/store.py:104` et `src/rag_tools/tools.py:79`.
- **Impact :** le format de stockage a maintenant trois propriétaires implicites ; un port d'écriture serait le bon endroit pour lui.
- **Recommandation :** port d'écriture `ArticleIndex.replace_all(chunks, texts_for_embedding)` dans `store.py` ; suppression de `vectorstore`.
- **Solution alternative :** aucune nécessaire.

### [LOW] MOD-F6 — Journalisation globale configurée à l'import du cœur (partiellement corrigé)
- **Preuves :** `src/rag_app/service.py:21-26` (niveaux de journalisation de bibliothèques tierces modifiés à l'import), `src/rag_app/service.py:52-71` (formateur et configuration), importés par `src/rag_app/runtime.py:32`.
- **Impact :** importer le cœur (tests, `evaluate.py`, `serve_web.py`) change la journalisation du processus par effet de bord.
- **Recommandation :** `src/rag_app/logs.py` (`JsonFormatter`, `configure_local_logging`, `quiet_third_party()`), appelé explicitement par les points d'entrée.
- **Solution alternative :** aucune nécessaire.

### [LOW] MOD-F9 — Connaissances propres au projet dans des modules réutilisables (partiellement corrigé, inchangé)
- **Preuves :** `infra/modules/github-oidc/main.tf:108-111`, `infra/modules/web-acl/main.tf:7`, `infra/modules/container-registry/variables.tf:34-35`.
- **Impact :** faible.
- **Recommandation :** variables `content_memory_actions`, `description`, validation `^arn:aws[a-z-]*:lambda:`.
- **Solution alternative :** aucune nécessaire.

### [INFO] MOD-F10 — Documentation des paquets en retard, image plus large que nécessaire (partiellement corrigé)
- **Preuves :** `src/rag_app/__init__.py:6-11` (omet six modules) ; `src/rag_bff/__init__.py` vide ; `Dockerfile.runtime:34`.
- **Impact :** carte du paquet trompeuse ; ingestion et génération des contextes embarquées dans l'image du Runtime.
- **Recommandation :** compléter les docstrings ; isoler l'outillage hors ligne (`ingest`, `contexts`, `chunking`) dans un sous-paquet exclu de l'image.
- **Solution alternative :** aucune nécessaire.

### [INFO] MOD-F16 — Une distribution, trois paquets, imports par `sys.path` (inchangé)
- **Preuves :** `pyproject.toml:51`, `pyproject.toml:66`, `scripts/call_gateway.py:24`, `scripts/evaluate_retrieval.py:30`, `scripts/list_articles.py:19`.
- **Impact :** aucun défaut aujourd'hui ; scripts fragiles à un déplacement.
- **Recommandation :** espace de travail uv ou plusieurs `module-name`, pour importer `rag_tools`, `rag_bff` et le client de MOD-F17 sans `sys.path`.
- **Solution alternative :** aucune nécessaire.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| MOD-01 | Forte cohésion : une responsabilité claire par module | Partial | Bon : `src/rag_bff/guardrail.py:1-15`, `src/rag_app/contexts.py:1-16`, `src/rag_app/runtime.py:1-23`, `src/rag_tools/tools.py:1-8`. Écarts : `src/rag_app/service.py:21-71` (MOD-F6), `evaluate.py:26-29` (MOD-F3), `infra/modules/observability/main.tf:50-54` (MOD-F19) |
| MOD-02 | Interfaces publiques claires et documentées ; internes encapsulés | Partial | Bon : `src/rag_app/runtime.py:1-23`, `src/rag_bff/handler.py:1-18`, `src/rag_tools/tool_schemas.json`. Écarts : `src/rag_app/chunking.py:90-93` (MOD-F4), `infra/layers/gateway/main.tf:10-12` (MOD-F11), `src/rag_app/__init__.py:6-11` (MOD-F10) |
| MOD-03 | Frontières par domaine ou fonctionnalité | Met | `infra/layers/{data,tools,gateway,agent,bff,edge,observability}`, `src/rag_tools/__init__.py:1-11`, `src/rag_bff/guardrail.py:1-15`, `infra/account/main.tf:16-37` |
| MOD-04 | Faible duplication (DRY) | Partial | Bon : `infra/envs/prod/agent/main.tf:5-17`, contrats. Écarts : `scripts/evaluate_adversarial.py:72-96`, `redteam/provider.py:29-44` (MOD-F17) ; `src/rag_tools/tools.py:31-42` (MOD-F13) ; `infra/modules/rag-tools/main.tf:10-63` (MOD-F14) ; `scripts/bench_contextual.py:26-46` (MOD-F18) ; `infra/layers/agent/main.tf:62-66` (MOD-F8) |
| MOD-05 | Pas de module « dieu » ; tailles raisonnables | Met | Plus gros fichiers : `infra/modules/observability/main.tf` (523, déclaratif, une capacité), `infra/account/main.tf` (428), `scripts/evaluate_agentcore.py` (306), `evaluate.py` (237) ; code applicatif ≤ 194 lignes par fichier (`src/rag_bff/handler.py`) |
| MOD-06 | Direction des dépendances saine ; pas de cycle | Met | `src/rag_app/runtime.py:30-32` → `src/rag_app/service.py:15-19` → `src/rag_app/agent.py:23-25` ; `src/rag_app/contexts.py:24` ; modules Terraform sans appel mutuel, composés par les couches (MOD-F12 corrigé) |
| MOD-07 | Unités réutilisables sans couplage global caché | Partial | Bon : `infra/modules/contract-read`, `src/rag_app/gateway.py:47-52`. Écarts : `infra/modules/github-oidc/main.tf:108-111` (MOD-F9), `src/rag_tools/tools.py:134-141` (MOD-F13), `infra/modules/frontend/main.tf:170` (MOD-F8), `infra/modules/observability/main.tf:277-279` (MOD-F19) |
| MOD-08 | Organisation cohérente et facile à parcourir | Partial | Bon : `infra/{account,shared,modules,layers,envs}`, `src/{rag_app,rag_tools,rag_bff}`, `scripts/`. Écarts : porte à la racine `evaluate.py:26`, `call_api.py:1-15` (MOD-F3) ; client de la red team hors de `scripts/` `redteam/provider.py` (MOD-F17) ; `scripts/env.sh:124`, `.github/workflows/pull-request.yml:71` (MOD-F15) ; `scripts/evaluate_retrieval.py:30` (MOD-F16) |
| MOD-09 | Séparation des préoccupations (domaine, infra, E/S) | Met | Domaine `src/rag_app/agent.py:54-123`, `src/rag_tools/tools.py:45-82` ; infrastructure `src/rag_app/gateway.py:47-93`, `src/rag_app/store.py:47-130` ; E/S `src/rag_app/runtime.py:60-84`, `src/rag_bff/handler.py:122-194` |
| MOD-10 | Surface publique minimale | Partial | Bon : sorties Terraform minimales (`infra/layers/agent/main.tf` contrat de 7 clés). Écarts : `src/rag_app/store.py:109-111`, `src/rag_app/ingest.py:43` (MOD-F5) ; aucun `__all__` |

Calcul : (0,75 + 0,75 + 1,0 + 0,75 + 1,0 + 1,5 + 0,5 + 0,5 + 1,0 + 0,25) / 11,5 = 8,0 / 11,5 = **70/100**, soit une maturité de 3 (Defined).

## Améliorations priorisées
| priorité | action | effort |
|----------|--------|--------|
| P1 | Client unique du service déployé (`contract`, `ask_bff`, `ask_runtime`) pour les portes, les scripts et la red team ; `BLOCKED_MESSAGE` importé (MOD-F17) | S |
| P1 | Test de contrat `vector_id` ↔ `article_keys`, puis module partagé limité à la bibliothèque standard (MOD-F13) | S |
| P1 | Propriétaire des noms réservés : module `naming`, sélecteurs CloudTrail tirés des contrats `role-name` (MOD-F11) | S |
| P2 | Sortir la porte de référence du laboratoire (`scripts/evaluate_reference.py`) (MOD-F3) | S |
| P2 | Schéma `ChunkMetadata` / `Passage` déclaré et testé (MOD-F4) | S |
| P2 | Dériver `RAG_MAX_TOOL_CONCURRENCY`, délai et ARN de mémoire des contrats (MOD-F8) | S |
| P3 | Module `lambda-zip-function` à plusieurs dossiers (MOD-F14) | M |
| P3 | `observability` sans mode « ancienne Lambda » (MOD-F19) ; banc E2 rattaché ou archivé (MOD-F18) | S |
| P3 | Liste unique des couches (MOD-F15) ; `logs.py` (MOD-F6) ; port d'écriture du store (MOD-F5) | S |
| P3 | Docstrings, image sans outillage hors ligne, imports sans `sys.path` ; paramètres de `github-oidc`, `web-acl`, `container-registry` (MOD-F10, MOD-F16, MOD-F9) | S |

## Notes et hypothèses
- Statique, commit `3e78d33d5f74` (worktree `docs/e3-documentation`). AWS en direct non utilisé (inutile pour ce pilier).
- Lus en entier : `src/rag_app/{__init__,service,runtime,config,contexts,store,ingest,agent,gateway}.py`, `src/rag_tools/*`, `src/rag_bff/{handler,guardrail}.py`, `call_api.py`, `redteam/provider.py`, `scripts/{call_bff,invoke_runtime,bench_contextual}.py`, `infra/layers/{observability,bff}/main.tf`. Lus partiellement : `evaluate.py`, `serve_web.py`, `scripts/{evaluate_agentcore,evaluate_adversarial,evaluate_retrieval,copy_vectors}.py`, `infra/layers/{agent,tools,gateway}/main.tf`, `infra/{account,shared}/main.tf`, `infra/modules/{observability,bff,rag-tools,github-oidc,frontend}`, `pyproject.toml`, `Dockerfile.runtime`, workflows. Non relus : `src/rag_app/{chunking,memory,errors,providers}.py` au-delà des lignes citées, `infra/bootstrap`, `web/`, le reste du laboratoire.
- Aucun outil de graphe d'imports ni de détection de duplication installé (`contexte/tools.txt`) : graphe établi par lecture des `import`, duplications par comparaison. ruff, tflint et checkov ne relèvent rien de propre à la modularité.
- Choix délibérés non pénalisés : noms réservés pour casser les cycles (ADR-0075, ADR-0082) ; paquets d'outils et de BFF sans LangChain (ADR-0072, ADR-0082). Ce sont leurs conséquences sans propriétaire ni test qui sont notées.
- Renvois sans double comptage : transport des valeurs entre couches et noms d'événements partagés → Découplage (10) ; contrôles de sécurité reposant sur des noms → Sécurité (02) ; taille et options du module `observability` → Terraform (08).
- Aucun constat Critical ni High : pas de cycle, pas d'objet « dieu ». MOD-F17 est le seul constat nouveau de sévérité Medium ; il touche l'outillage de la CI, pas le chemin servi.
