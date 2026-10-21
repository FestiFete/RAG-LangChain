# Modularité — Audit

**Score :** 65/100  **Maturité :** 3 (Defined)  **Couverture :** 90 %  **Confiance :** high
**Applicable :** oui

## Charte et périmètre
Cette dimension évalue le découpage du système en unités (paquet Python `src/rag_app/`, modules Terraform `infra/modules/*`, couches `infra/shared` et `infra/envs/dev/*`, scripts utilisés par la CI) : cohésion, netteté des frontières, qualité des interfaces, réutilisation sans duplication. Références : théorie cohésion/couplage, SOLID (SRP, ISP), package-by-feature, frontières propres, DRY.

Hors périmètre, avec renvois :
- dépendances d'exécution entre couches (contrats SSM, ordre de déploiement) : **Découplage (10)** ;
- mécanique Terraform (conventions de fichiers, versions, backends, `default_tags` dupliqués) : **Terraform (08)** ;
- choix d'architecture d'ensemble : **Architecture (07)**.

Les scripts du laboratoire à la racine (V1-V4) sont hors périmètre, à l'exception de `evaluate.py` et `call_api.py`, utilisés par la CI (`.github/workflows/deploy-dev.yml:133`).

## Points forts
- **Port de stockage explicite et fabriques injectables** : `ArticleStore` est un `Protocol` à deux méthodes, avec deux implémentations choisies par configuration ; les fournisseurs de modèles sont isolés dans une seule fabrique. _Preuves : `src/rag_app/store.py:17-20`, `src/rag_app/store.py:126-129`, `src/rag_app/providers.py:1-48`_
- **Injection de dépendances dans l'agent, sans variable globale** : `build_agent(llm, store, settings)` ne dépend que d'abstractions (`BaseChatModel`, `ArticleStore`) ; les outils sont des fermetures. _Preuves : `src/rag_app/agent.py:20-21`, `src/rag_app/agent.py:85-86`_
- **Logique de domaine pure séparée des E/S** : le découpage sépare extraction PDF (import différé), recollage et machine à états testable sans PDF. _Preuves : `src/rag_app/chunking.py:3-6`, `src/rag_app/chunking.py:41-42`, `tests/test_chunking.py:1`_
- **Graphe d'imports acyclique et orienté** : `config` ← `providers` ← `store` ← `agent` ← `handler` ; `chunking` est une feuille ; `tracing` ne dépend que de `config`. _Preuves : `src/rag_app/agent.py:20-21`, `src/rag_app/store.py:12-14`, `src/rag_app/handler.py:20-24`, `src/rag_app/tracing.py:13`_
- **Configuration centralisée (12-factor)** : un seul `Settings` à préfixe `RAG_`, chargé une fois par processus. _Preuve : `src/rag_app/config.py:18-66`_
- **Modules Terraform cohésifs et indépendants de l'environnement et du compte**, un par capacité (API, base vectorielle, registre, façade, WAF, observabilité, budget, OIDC) ; aucun module n'en appelle un autre. _Preuves : `infra/modules/rag-api/main.tf:1-2`, `infra/modules/vector-store/main.tf:1-2`, `infra/modules/container-registry/main.tf:1-2`, `infra/modules/frontend/main.tf:1-3`_
- **Interfaces de modules documentées et validées** : descriptions systématiques, validations d'entrée (empreinte d'image, Function URL, nom de bucket), sorties peu nombreuses et décrites, README générés par terraform-docs pour les 8 modules. _Preuves : `infra/modules/rag-api/variables.tf:11-19`, `infra/modules/frontend/variables.tf:26-34`, `infra/modules/vector-store/variables.tf:16-24`, `infra/modules/rag-api/outputs.tf:1-29`_
- **Couches découpées par domaine** (data, app, edge, observability ; shared pour le registre et l'OIDC). _Preuves : `infra/envs/dev/data/main.tf:1`, `infra/envs/dev/app/main.tf:1-2`, `infra/envs/dev/edge/main.tf:1-2`, `infra/shared/main.tf:1`_
- **Unité déployable réduite aux dépendances de production** : groupes `local`/`lab`/`dev` exclus de l'image. _Preuves : `pyproject.toml:8-14`, `Dockerfile:28`, `Dockerfile:35`_
- **Tests écrits contre les interfaces**, avec des doublures (base et LLM factices). _Preuve : `tests/conftest.py:17-50`_

## Faiblesses / constats

### [MEDIUM] MOD-F1 — Le motif « contrat SSM » n'est pas factorisé : six copies pour la publication, trois pour la lecture
- **Preuves :** publication `infra/envs/dev/data/main.tf:31-39`, `infra/envs/dev/app/main.tf:99-107`, `infra/envs/dev/edge/main.tf:61-69`, `infra/envs/dev/observability/main.tf:50-63`, `infra/shared/main.tf:43-51`, `infra/shared/main.tf:53-61` ; lecture et `nonsensitive` `infra/envs/dev/app/main.tf:12-27`, `infra/envs/dev/edge/main.tf:10-17`, `infra/envs/dev/observability/main.tf:4-22` ; chemins écrits à la main des deux côtés : producteur `infra/envs/dev/data/main.tf:35`, consommateur `infra/envs/dev/app/main.tf:14`.
- **Impact :** la convention `/<projet>/<env>/<couche>/<clé>` (ADR-0027) n'est portée par aucune unité. Elle est recopiée en chaînes littérales dans chaque racine, avec la même exception checkov. Avec `envs/prod/*`, il y aura une quinzaine de copies, et une faute de frappe dans un chemin ne se verra qu'au `plan` de la couche consommatrice.
- **Recommandation :** créer un petit module `ssm-contract`, en mode publication (`project`, `environment`, `layer`, `values` → paramètres String) et en mode lecture (`layer`, `keys` → map non sensible), ou deux modules jumeaux `contract-publish` et `contract-read`. La convention de chemin et l'exception checkov n'existeraient alors qu'une fois.
- **Solution alternative :** déclarer les chemins dans un module `naming` qui ne crée aucune ressource (sorties = chemins par couche), puis le consommer dans chaque racine. Avantages : pas de ressource déplacée, aucune migration d'état. Inconvénients : la boucle `aws_ssm_parameter` reste recopiée. Effort S. Impact : maintenabilité +, Terraform (08) +. _Le couplage par SSM lui-même relève de la dimension 10._

### [MEDIUM] MOD-F2 — Racine `envs/dev/app` trop épaisse : le câblage applicatif (ARN Bedrock, carte `RAG_*`, chemins LangFuse) devra être recopié dans `envs/prod/app`
- **Preuves :** construction des ARN de profils et de modèles `infra/envs/dev/app/main.tf:45-53` ; chemins SSM LangFuse `infra/envs/dev/app/main.tf:38-43` et ARN dérivés `infra/envs/dev/app/main.tf:66` ; contrat de configuration de `rag_app` (14 variables `RAG_*`, dont des limites en dur `"800"`, `"500"`, `"10"`) `infra/envs/dev/app/main.tf:69-85` ; ce contrat est défini côté code dans `src/rag_app/config.py:27-60`. Le plan P7 prévoit des racines prod qui appellent les mêmes modules : `docs/roadmap-production.md:153`.
- **Impact :** le module `rag-api` est une Lambda générique, mais la connaissance du contrat de configuration de l'application (noms `RAG_*`, règle `eu.` → modèle de fondation, chemins des secrets) vit dans la racine d'environnement. La stratégie décidée (« mêmes modules, autres valeurs ») ne mutualise donc pas cette logique : environ 60 lignes de logique, et non de valeurs, seront dupliquées entre dev et prod, avec un risque réel de dérive (une limite ou une variable ajoutée en dev et oubliée en prod).
- **Recommandation :** remonter ce câblage dans une unité réutilisée. Soit `rag-api` accepte des entrées métier typées (`llm_model`, `embedding_model`, `vector_store = {bucket, index, index_arn}`, `limits = {...}`, `langfuse = {enabled, parameter_prefix}`) et construit lui-même ARN et variables d'environnement. Soit un module de composition `rag-app-layer` encapsule lecture des contrats, appel de `rag-api` et publication du contrat. `envs/<env>/app/main.tf` se réduit alors à un appel de module plus des valeurs.
- **Solution alternative :** une seule racine paramétrée par `-var-file=envs/<env>.tfvars` et une clé de backend fournie à l'init (`-backend-config`). Avantages : zéro duplication de logique. Inconvénients : contredit la décision « dossiers `envs/prod/*` », rend le rayon d'impact moins lisible et ajoute de la rigueur à l'init. Effort M. Impact : Terraform (08) ±, fiabilité + (moins de dérive dev/prod).

### [MEDIUM] MOD-F3 — Le garde-fou qualité de la CI vit dans le laboratoire et dépend, dès l'import, de la configuration du laboratoire
- **Preuves :** `evaluate.py:24` (`from config import COLLECTION_ARTICLES, K`, le `config.py` racine du laboratoire) ; lecture de `eval_questions.json` relative au répertoire courant à l'import `evaluate.py:26-27` ; le même fichier mêle 4 pipelines du laboratoire (`evaluate.py:30-72`, `evaluate.py:90-97`) et les pipelines de production et de CI (`evaluate.py:100-138`, `evaluate.py:207-229`) ; dépendance vers un autre script racine `evaluate.py:126` (`from call_api import ask`) ; utilisé comme gate `.github/workflows/deploy-dev.yml:133`. Homonymes trompeurs : `config.py` et `ingest.py` existent à la racine **et** dans `src/rag_app/`.
- **Impact :** un composant critique de la chaîne de livraison (il bloquera la promotion en prod, ADR-0058) dépend de code que l'ADR-0036 déclare figé et hors production, ce qui inverse la direction de dépendance voulue. Supprimer ou renommer une constante du laboratoire casse la CI. Le gate et son client signé ne sont ni dans le paquet testé ni couverts par `tests/`.
- **Recommandation :** extraire le cœur métrique et le gate (`retrieval_rank`, `missing_keywords`, `cited_pages`, `evaluate`, `gate`, `GATE`) ainsi que le client SigV4 (`call_api.py`) dans une unité de production, par exemple `src/rag_app/evaluation.py` et `src/rag_app/client.py`, ou un paquet `tools/` dédié, avec ses tests. `evaluate.py` reste un point d'entrée du laboratoire qui importe cette unité, et non l'inverse.
- **Solution alternative :** a minima, déplacer l'import `from config import …` dans les fonctions du laboratoire (comme `evaluate.py:37`) et résoudre `eval_questions.json` par rapport à `__file__`. Avantages : 5 lignes, risque nul. Inconvénients : la cohésion du fichier reste faible. Effort S. Impact : excellence opérationnelle +, maintenabilité +.

### [MEDIUM] MOD-F4 — Le schéma des métadonnées de chunk et de la réponse `sources` est une interface implicite, répétée en clés littérales
- **Preuves :** production du schéma `src/rag_app/chunking.py:90-94` ; consommateurs `src/rag_app/store.py:44`, `src/rag_app/store.py:65`, `src/rag_app/store.py:76`, `src/rag_app/store.py:81-82`, `src/rag_app/agent.py:44`, `src/rag_app/handler.py:100-103`, `evaluate.py:134`, `evaluate.py:158`, `web/app.js:56-58` ; classement filtrable ou non dupliqué en Terraform `infra/envs/dev/data/main.tf:15` ; la constante de domaine `CONSTITUTION` est importée de `chunking` par `store` (`src/rag_app/store.py:12`).
- **Impact :** les clés `texte`, `article`, `alineas`, `pages`, `page` sont le contrat de données central du système (filtre `get_article`, identifiants déterministes, sources affichées, gate CI, configuration de l'index), mais aucun type ni constante ne le déclare. Renommer une clé dans `chunking` casse silencieusement le filtre S3 Vectors (aucun résultat, donc un refus) et l'affichage, et les tests ne le détectent pas puisque `tests/conftest.py:12-14` recopie lui aussi les clés.
- **Recommandation :** introduire `src/rag_app/schema.py` (un `TypedDict` `ChunkMetadata` et un `TypedDict` `Source`, ainsi que les constantes de clés, `FILTERABLE_KEYS` et `CONSTITUTION`), l'importer depuis `chunking`, `store`, `agent`, `handler` et les tests, et ajouter un test qui vérifie que les clés non filtrables Terraform correspondent au schéma (lecture du `main.tf` ou d'un JSON partagé). _La propagation inter-couches (Terraform, web) relève aussi de la dimension 10 ; ici, seul le défaut d'interface est noté._
- **Solution alternative :** aucune meilleure. Un schéma pydantic serait plus lourd sans gain pour 6 clés.

### [MEDIUM] MOD-F7 — `budget-guard`, de portée compte, est instancié dans une couche d'environnement
- **Preuves :** `infra/envs/dev/observability/main.tf:37-47` (le commentaire des lignes 38-39 reconnaît que le budget porte sur tout le compte et « passera dans une couche de compte ») ; le module `observability` autorise `budgets.amazonaws.com` à publier sur son sujet SNS, ce qui suppose connu son consommateur `budget-guard` (`infra/modules/observability/main.tf:21-28`).
- **Impact :** la frontière d'unité ne suit pas la portée de la ressource. Avec la stratégie décidée (copie de `envs/dev/observability` vers `envs/prod/observability`), on obtiendrait deux budgets mensuels sur le même compte, chacun avec son coupe-circuit, et chaque environnement protégerait seulement son propre rôle. C'est connu et planifié, mais rien dans la structure ne l'empêche aujourd'hui.
- **Recommandation :** avant P7, créer une couche `infra/account/` (ou étendre `infra/shared`) qui instancie `budget-guard` et un sujet SNS d'alertes de compte, et y protéger les rôles de tous les environnements (lus dans les contrats `/rag/<env>/api/role-name`). `observability` cesse alors de connaître Budgets, ou reçoit la liste des services publieurs en variable.
- **Solution alternative :** garder le budget dans `envs/dev/observability` et lui passer les noms de rôle des deux environnements. Avantages : rien à migrer. Inconvénients : dev porte une responsabilité de prod, et l'ordre de déploiement s'inverse. Effort S. Impact : coût +, architecture (07) +.

### [LOW] MOD-F5 — L'abstraction de stockage ne couvre que la lecture : l'ingestion la contourne et touche à des éléments internes
- **Preuves :** `src/rag_app/ingest.py:24-35` reconstruit un `Chroma` (duplique `src/rag_app/store.py:53-57`) et lit l'attribut privé `store._collection` (`src/rag_app/ingest.py:35`) ; `S3VectorsArticleStore.vectorstore` expose l'objet LangChain interne (`src/rag_app/store.py:108-110`), que `src/rag_app/ingest.py:40-60` utilise pour piloter directement le client boto3 (`get_index`, `list_vectors`, `delete`).
- **Impact :** la connaissance S3 Vectors est répartie entre `store.py` et `ingest.py`, et le choix de base est refait par un `if` dans `ingest` (`src/rag_app/ingest.py:21`) au lieu de passer par `build_store`. Un troisième backend demanderait de modifier deux modules (principe ouvert/fermé).
- **Recommandation :** ajouter un port d'écriture (`ArticleIndex.replace_all(chunks) -> int`) implémenté par les deux classes de `store.py` ; `ingest` se réduit alors à `load_articles` puis `build_index(settings).replace_all(...)`, et la propriété `vectorstore` disparaît.
- **Solution alternative :** aucune nécessaire. La taille du code rend le correctif court.

### [LOW] MOD-F6 — `handler.py` cumule routage HTTP, configuration globale de la journalisation et outillage local
- **Preuves :** niveaux de journalisation de bibliothèques tierces fixés à l'import `src/rag_app/handler.py:28-33` ; formateur JSON et configuration locale `src/rag_app/handler.py:62-81` ; fabrique d'événements de test `src/rag_app/handler.py:159-165` ; singletons de module `src/rag_app/handler.py:34-53`, que les tests remplacent par `monkeypatch` sur des globales (`tests/test_handler.py:21-23`).
- **Impact :** le module est petit (172 lignes), mais importer `rag_app.handler` (comme le fait `serve_web.py:18`) modifie l'état global du `logging` ; la journalisation n'est pas réutilisable par `ingest` ou `tracing`. Écart au principe SRP, sans gravité.
- **Recommandation :** extraire `src/rag_app/logs.py` (`JsonFormatter`, `configure_local_logging`, `quiet_third_party()`, `log()`), et déplacer `make_event` dans `tests/` ou dans un module `rag_app.local`.
- **Solution alternative :** aucune nécessaire.

### [LOW] MOD-F8 — Des invariants partagés entre modules sont dupliqués au lieu d'être transmis
- **Preuves :** timeout de 30 s à trois endroits : `infra/modules/rag-api/variables.tf:38-47`, `infra/modules/observability/variables.tf:22-26` (jamais passé par la racine, `infra/envs/dev/observability/main.tf:24-35`) et en dur dans `infra/modules/frontend/main.tf:170` (« = timeout de la Lambda », non paramétrable) ; prix de Haiku 4.5 en valeur par défaut du module d'observabilité (`infra/modules/observability/variables.tf:49-59`), sans lien avec le modèle choisi en `infra/envs/dev/app/variables.tf:29-33`.
- **Impact :** changer le timeout de la Lambda ou le modèle laisse des alarmes ou une origine CloudFront incohérentes, sans aucune erreur au `plan`.
- **Recommandation :** publier `timeout` dans le contrat de la couche app et le transmettre à `observability` et à `frontend` (nouvelle variable `api_origin_read_timeout`) ; rapprocher les prix du modèle (table indexée par identifiant de modèle, passée à la couche observability).
- **Solution alternative :** aucune nécessaire. _Le transport inter-couches relève de la dimension 10._

### [LOW] MOD-F9 — Connaissances propres au projet cachées dans des modules présentés comme réutilisables
- **Preuves :** liste des services du projet (S3 Vectors, Pricing Plan Manager) codée en dur dans le rôle de plan `infra/modules/github-oidc/main.tf:88-105` ; description « RAG demo protection » en dur `infra/modules/web-acl/main.tf:7` ; partition `arn:aws:` imposée par la validation `infra/modules/container-registry/variables.tf:32-35`, alors que les autres modules utilisent `aws_partition` (`infra/modules/github-oidc/main.tf:6`) ; principal Budgets dans `observability` (voir MOD-F7).
- **Impact :** la réutilisation hors de ce projet ou dans une autre partition demande d'éditer les modules. Couplage caché, mais faible.
- **Recommandation :** variables `extra_plan_read_actions` (valeur par défaut : la liste actuelle), `description` et `publisher_services` ; validation fondée sur un motif `^arn:aws[a-z-]*:lambda:`. _Les conventions de rédaction relèvent de la dimension 08._
- **Solution alternative :** aucune nécessaire.

### [INFO] MOD-F10 — Documentation du paquet en retard et unité déployable plus large que nécessaire
- **Preuves :** la carte des modules de `src/rag_app/__init__.py:6-11` omet `handler` et `tracing` ; l'image copie tout le paquet, ingestion comprise (`Dockerfile:35`), alors que `pymupdf4llm` n'y est pas (`pyproject.toml:18-22`, import différé `src/rag_app/chunking.py:42`).
- **Impact :** faible : documentation trompeuse pour un nouveau lecteur ; code d'ingestion inerte dans la Lambda.
- **Recommandation :** compléter la docstring. Éventuellement, exclure `ingest.py` et l'extraction PDF de l'image, ou les isoler dans un sous-paquet `rag_app.offline`.
- **Solution alternative :** aucune nécessaire.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| MOD-01 | Forte cohésion : une responsabilité claire par module | Partial | Bon : `src/rag_app/providers.py:1`, `src/rag_app/store.py:1`, `src/rag_app/chunking.py:1-7`, `infra/modules/rag-api/main.tf:1-2`. Écarts : `src/rag_app/handler.py:28-81` (MOD-F6), `evaluate.py:30-138` (MOD-F3) |
| MOD-02 | Interfaces publiques claires et documentées ; éléments internes encapsulés | Partial | Bon : `src/rag_app/store.py:17-20`, `infra/modules/rag-api/variables.tf:1-91`, `infra/modules/frontend/variables.tf:26-34`. Écarts : schéma implicite `src/rag_app/chunking.py:90-94` (MOD-F4) ; `src/rag_app/ingest.py:35` (MOD-F5) ; `src/rag_app/__init__.py:6-11` (MOD-F10) |
| MOD-03 | Frontières par domaine ou fonctionnalité, pas de fourre-tout technique | Partial | Bon : `infra/envs/dev/data/main.tf:1`, `infra/envs/dev/edge/main.tf:1-2`, modules par capacité. Écarts : `infra/envs/dev/observability/main.tf:37-47` (MOD-F7) ; outils CI au milieu du laboratoire, `evaluate.py:24` (MOD-F3) |
| MOD-04 | Faible duplication : logique partagée factorisée (DRY) | Partial | Bon : modules communs à dev et prod, `infra/envs/dev/app/main.tf:55-56`. Écarts : `infra/envs/dev/*/main.tf` contrats SSM (MOD-F1) ; `infra/envs/dev/app/main.tf:45-85` (MOD-F2) ; `infra/modules/frontend/main.tf:170` (MOD-F8) ; `src/rag_app/ingest.py:24-34` (MOD-F5) |
| MOD-05 | Pas de module ou fichier « dieu » ; tailles raisonnables et ciblées | Met | Plus gros fichiers : `infra/modules/observability/main.tf` (291 lignes, déclaratif), `infra/modules/frontend/main.tf` (235), `src/rag_app/handler.py` (172), `src/rag_app/agent.py` (151) ; modules de 1 à 11 ressources (`_context/inventory.md`) |
| MOD-06 | Direction des dépendances saine (abstractions stables ; pas de cycle) | Met | `src/rag_app/agent.py:20-21` (dépend du `Protocol`), `src/rag_app/store.py:12-14`, `src/rag_app/handler.py:20-24` ; aucun cycle ; modules Terraform sans appel entre eux. L'inversion `evaluate.py:24` est comptée en MOD-03 et MOD-08 (MOD-F3) |
| MOD-07 | Unités réutilisables vraiment réutilisables (pas de couplage global caché) | Partial | Bon : modules indépendants de l'environnement et du compte, `infra/modules/vector-store/main.tf:1-2`, `infra/shared/main.tf:2`. Écarts : `infra/modules/github-oidc/main.tf:88-105`, `infra/modules/observability/main.tf:21-28`, `infra/modules/frontend/main.tf:170` (MOD-F8, MOD-F9) |
| MOD-08 | Organisation cohérente et facile à parcourir dans tout le dépôt | Partial | Bon : `src/` + `tests/` + `infra/{bootstrap,shared,modules,envs}` + `scripts/`. Écart : `evaluate.py` et `call_api.py` parmi une trentaine de scripts du laboratoire à la racine, homonymes `config.py` et `ingest.py` racine/paquet (MOD-F3) |
| MOD-09 | Séparation nette des préoccupations (domaine, infrastructure, E/S) | Met | Domaine pur `src/rag_app/chunking.py:66-136`, `src/rag_app/agent.py:43-82` ; infrastructure `src/rag_app/providers.py:13-48`, `src/rag_app/store.py:47-129` ; E/S `src/rag_app/handler.py:107-156` |
| MOD-10 | Surface publique minimale (pas de fuite d'éléments internes) | Partial | Bon : sorties Terraform minimales `infra/modules/vector-store/outputs.tf`, `infra/modules/web-acl/outputs.tf`. Écarts : `src/rag_app/store.py:108-110` (propriété `vectorstore`), `src/rag_app/ingest.py:35` (`_collection`), aucun `__all__` dans le paquet |

Calcul : (0,75 + 0,75 + 0,5 + 0,75 + 1,0 + 1,5 + 0,5 + 0,5 + 1,0 + 0,25) / 11,5 = 7,5 / 11,5 = **65/100**, soit une maturité de 3 (Defined).

## Améliorations priorisées
| priorité | action | effort |
|----------|--------|--------|
| P1 | Avant P7 : faire tenir chaque racine `envs/<env>/app` dans un appel de module plus des valeurs (enrichir `rag-api` ou créer un module de composition `rag-app-layer`) (MOD-F2) | M |
| P1 | Avant P7 : sortir `budget-guard` vers une couche de compte et retirer la connaissance de Budgets du module `observability` (MOD-F7) | S |
| P1 | Factoriser la publication et la lecture des contrats SSM dans un module unique (MOD-F1) | S |
| P2 | Extraire le gate qualité et le client SigV4 dans une unité de production testée ; supprimer la dépendance au `config.py` du laboratoire (MOD-F3) | S |
| P2 | Déclarer le schéma `ChunkMetadata` / `Source` dans `rag_app/schema.py` et tester la cohérence avec les clés non filtrables Terraform (MOD-F4) | S |
| P3 | Ajouter un port d'écriture au store et supprimer `vectorstore` et `_collection` hors de `store.py` (MOD-F5) | S |
| P3 | Extraire la journalisation de `handler.py` (MOD-F6) | S |
| P3 | Transmettre timeout et prix du modèle au lieu de les dupliquer ; paramétrer les éléments propres au projet dans `github-oidc`, `web-acl` et `container-registry` (MOD-F8, MOD-F9) | S |
| P3 | Mettre à jour la docstring de `rag_app/__init__.py` (MOD-F10) | S |

## Notes et hypothèses
- Mode statique uniquement (live_aws = OFF). Fichiers lus en entier : tout `src/rag_app/`, `tests/conftest.py`, les `main.tf`, `variables.tf` et `outputs.tf` des modules `rag-api`, `observability`, `frontend`, `budget-guard`, `github-oidc`, `container-registry` et `vector-store`, toutes les racines `infra/envs/dev/*` et `infra/shared`, `evaluate.py`, `call_api.py`, `Dockerfile`, `pyproject.toml`, `scripts/apply-layer.sh`, ADR-0027, ADR-0028 et ADR-0036. Lus partiellement : `infra/modules/web-acl/main.tf`, `web/app.js`, les autres tests (signatures). Non lus en détail : `infra/bootstrap/*`, les README des modules (leur existence et leur génération par terraform-docs sont vérifiées).
- Aucun outil d'analyse de modularité (graphe d'imports, détection de duplication) n'est installé : le graphe d'imports a été établi par lecture des `import` (`grep`), et la duplication Terraform par comparaison de fichiers (les `versions.tf` des racines sont identiques octet pour octet).
- Duplication assumée entre le laboratoire et le paquet (ADR-0036) : non pénalisée, puisque le laboratoire est hors périmètre. Seule la dépendance de la CI vers le laboratoire est notée (MOD-F3).
- La duplication des fichiers de base des racines (`providers.tf`, `backend.tf`, `versions.tf`, variables `project`/`environment`/`region`) découle du choix « un dossier par environnement et par couche » ; elle relève de la dimension 08 et n'est pas notée ici. MOD-F2 vise la **logique** de câblage, pas ces fichiers.
- Renvois sans double comptage : contrats SSM et propagation des schémas entre couches → dimension 10 ; conventions Terraform → dimension 08 ; portée compte ou environnement du budget → dimension 07 (MOD-F7 est noté ici pour la frontière d'unité).
- Aucun constat Critical ni High : pas de cycle de dépendances ni d'objet « dieu » ; les faiblesses portent sur la factorisation et la déclaration des interfaces, à traiter de préférence avant la création de `envs/prod/*`.
