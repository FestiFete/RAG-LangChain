# Maintenabilité — Audit

**Score :** 70/100  **Maturité :** 3 (Defined)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Cette dimension évalue la facilité à comprendre, modifier, tester et faire évoluer le code : lisibilité, tests, outillage d'analyse statique, documentation, cohérence des conventions, santé des dépendances et friction des changements.

Hors périmètre (renvois) : l'exploitation et la supervision relèvent de **01-operational-excellence** ; le découpage et les frontières de modules relèvent de **09-modularity** ; la structure Terraform relève de **08-terraform**. Les sujets partagés y sont signalés par renvoi, sans double comptage.

Périmètre examiné : `src/rag_app/` (9 fichiers, 857 lignes), `tests/` (7 fichiers, 34 fonctions de test, 50 cas), `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`, `.github/` (2 workflows, Dependabot), `Dockerfile`, `scripts/`, `README.md`, `docs/` (ADR, feuille de route, architecture), ainsi que `evaluate.py`, `call_api.py`, `serve_web.py` et `config.py` à la racine, parce que la CI ou le paquet en dépendent. Les autres scripts du laboratoire (V1-V4) ont seulement été échantillonnés, pour juger leur effet sur la lisibilité du dépôt.

## Points forts

- **Tests unitaires rapides et isolés, qui s'appuient sur des doublures** : `FakeStore` et `FakeChatModel` exécutent le **vrai** graphe LangGraph sans réseau, sans modèle et sans PDF. Les 50 cas passent en 0,58 s. — _preuve : `tests/conftest.py:17-50`, `_context/scans/pytest.txt` (« 50 passed in 0.58s »)_
- **Tests de propriétés métier sensibles** : refus sans sources, aucune fuite d'erreur interne, journaux sans contenu de question, traces LangFuse masquées (vérifiées avec un exportateur OpenTelemetry en mémoire). — _preuve : `tests/test_agent.py:39-57`, `tests/test_handler.py:70-98`, `tests/test_tracing.py:38-61`_
- **Code de production conçu pour être testé** : dépendances injectées dans `build_agent(llm, store, settings)`, interface `ArticleStore` (Protocol), outils définis comme fermetures, sans variable globale. — _preuve : `src/rag_app/agent.py:85-123`, `src/rag_app/store.py:17-20`_
- **Configuration centralisée et typée** (pydantic-settings, `Literal`, `SecretStr`) : aucun nom de modèle ni de ressource n'est écrit en dur dans la logique. — _preuve : `src/rag_app/config.py:18-60`_
- **Lisibilité** : fonctions courtes (la plus longue du paquet fait 37 lignes, `chunk_paragraphs`), docstrings qui expliquent le *pourquoi* (sur-échantillonnage S3 Vectors, journaux tiers mis en sourdine, refus « pur »). — _preuve : `src/rag_app/store.py:88-91`, `src/rag_app/handler.py:30-33`, `src/rag_app/agent.py:74-82`_
- **Mêmes contrôles au poste et en CI** : un seul `pre-commit run --all-files` dans le workflow des PR, avec des versions de hooks figées. — _preuve : `.github/workflows/pull-request.yml:57`, `.pre-commit-config.yaml:1-63`_
- **Dépendances figées et suivies** : `uv.lock` ; images de base figées par empreinte ; Dependabot couvre 5 écosystèmes avec un délai de 7 jours ; `pip-audit --strict` sur les dépendances de production, sans aucune vulnérabilité. — _preuve : `Dockerfile:13`, `Dockerfile:16`, `.github/dependabot.yml:8-64`, `.pre-commit-config.yaml:55-63`, `_context/scans/pip-audit-prod.txt`_
- **Documentation des décisions exceptionnelle** : 59 ADR indexés, schémas d'architecture (Mermaid), feuille de route datée et à jour au 2026-10-21. — _preuve : `docs/adr/README.md:67`, `docs/architecture/08-application-rag-app.md:1-74`, `docs/roadmap-production.md:9-16`_
- **Aucune dette laissée dans le code** : aucun marqueur TODO, FIXME, XXX ou HACK, et aucun bloc de code commenté (vérifié par grep sur `*.py`, `*.sh`, `*.yml`, `*.tf`, `*.js`). Scripts shell stricts. — _preuve : `scripts/apply-layer.sh:8`, `scripts/push-image.sh:7`_

## Faiblesses / constats

### [MEDIUM] MNT-F1 — Aucune analyse statique Python : ni linter, ni formateur, ni vérificateur de types
- **Preuve :** `.pre-commit-config.yaml:1-63` (hooks : fichiers, gitleaks, Terraform, actionlint, pytest, pip-audit, aucun outil Python d'analyse) ; `pyproject.toml:30-32` (groupe `dev` = `pytest` seul, aucune section `[tool.ruff]` ou `[tool.mypy]`) ; `_context/tools.txt` (`ruff absent`) ; lignes de plus de 120 caractères non signalées : `src/rag_app/agent.py:27`, `src/rag_app/ingest.py:48`, `src/rag_app/ingest.py:67-68`, `src/rag_app/tracing.py:63`.
- **Impact :** l'IaC est très outillée (fmt, validate, tflint, checkov, actionlint), mais le langage de l'application ne l'est pas du tout. La cohérence du style repose sur la discipline d'un seul mainteneur. Les erreurs détectables statiquement (import inutilisé, variable non définie dans une branche rare, mauvais type passé à un adaptateur LangChain) ne sont vues qu'à l'exécution, parfois après le déploiement. Les annotations de type, présentes, ne sont jamais vérifiées. `web/app.js` n'est pas non plus analysé.
- **Recommandation :** ajouter `ruff` (lint et format) en hook pre-commit, figé par révision, avec une configuration minimale dans `pyproject.toml` (`line-length`, règles `E`, `F`, `I`, `B`, `UP`) ; puis `mypy` ou `pyright` sur `src/rag_app` seulement, en mode progressif.
- **Alternative :** un seul outil, `ruff` avec les règles `ANN` (annotations), au lieu d'un vérificateur de types complet. Avantages : un hook unique, très rapide, sans stubs à gérer. Inconvénients : ne vérifie pas la cohérence des types, seulement leur présence. Effort : S. Impact sur les autres dimensions : 01-operational-excellence + (moins d'incidents liés au code).

### [MEDIUM] MNT-F2 — Le garde-fou qualité de la CI vit dans le laboratoire, sans test, et dépend de sa configuration
- **Preuve :** `.github/workflows/deploy-dev.yml:133` (`uv run python evaluate.py lambda --gate`) ; `evaluate.py:24` (`from config import COLLECTION_ARTICLES, K`, la configuration du **laboratoire**) ; `evaluate.py:26-27` (lecture de `eval_questions.json` dès l'import, relative au répertoire courant) ; `evaluate.py:133` et `evaluate.py:157` (erreur signalée par la chaîne sentinelle `"erreur"`) ; `evaluate.py:141-143` et `evaluate.py:207-215` (seuils et logique du garde-fou) ; `evaluate.py:218-233` (aiguillage par `if/elif`, en doublon partiel du dictionnaire `PIPELINES`, `evaluate.py:90-97`) ; `docs/adr/0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md:37` (« le laboratoire n'évolue plus »).
- **Impact :** le contrôle qui décide si une version peut aller en production (ADR-0058) est le code le moins outillé du dépôt. Il est hors paquet, sans aucun test (aucun test de `gate()`, de `cited_pages()` ni de `evaluate()`), avec un effet de bord à l'import, et couplé aux constantes V1 du laboratoire. Une régression du garde-fou passerait inaperçue : un seuil mal comparé ou une erreur HTTP non comptée suffirait. Le constat contredit aussi l'ADR-0036, puisque le laboratoire a continué d'évoluer (P3.5, P6.3) pour porter un rôle de production.
- **Recommandation :** extraire `gate`, `evaluate` (sans affichage), `retrieval_rank`, `missing_keywords` et `cited_pages` dans un module du paquet (par exemple `rag_app/evaluation.py`), et le client SigV4 de `call_api.py` dans un module outillé (`rag_app/client.py` ou `tools/`). Les couvrir par des tests unitaires (seuils, erreurs, absence de pages attendues). Remplacer la sentinelle `"erreur"` par un champ explicite.
- **Alternative :** garder `evaluate.py` à la racine comme simple point d'entrée, mais lui ajouter `tests/test_evaluate.py` et supprimer l'import de `config`. Avantages : changement minimal, sans toucher au journal. Inconvénients : la frontière lab/prod reste floue. Effort : S. Impact sur les autres dimensions : 09-modularity +, 01-operational-excellence +.

### [MEDIUM] MNT-F3 — `ValueError` sert de signal « erreur du client » : une erreur interne de configuration devient une réponse 400 qui expose le message interne
- **Preuve :** `src/rag_app/handler.py:137-143` (`get_graph()` et `get_settings()` sont appelés dans le `try`, et `except ValueError` renvoie `error(400, str(exc), …)`) ; `src/rag_app/store.py:96-97` (`raise ValueError("RAG_S3_VECTOR_BUCKET est obligatoire …")` à la construction du graphe) ; `src/rag_app/config.py:18-24` (pydantic-settings, dont `ValidationError` est une sous-classe de `ValueError`, vérifié dans l'environnement installé : `issubclass(pydantic_core.ValidationError, ValueError) → True`) ; `tests/test_handler.py:70-76` (le test des erreurs internes n'utilise que `RuntimeError`).
- **Impact :** une configuration invalide au démarrage à froid (variable `RAG_*` erronée, bucket manquant) ou une `ValueError` levée dans une bibliothèque n'est pas traitée comme une erreur interne. Le visiteur reçoit un 400 avec le texte interne. L'événement est journalisé en `bad_request` au lieu de `internal_error`, ce qui le cache aux alarmes sur les 5xx. Le contrat d'erreur du gestionnaire dépend donc d'un type d'exception générique.
- **Recommandation :** définir une exception métier (`class BadRequest(ValueError)` ou `class ClientError(Exception)`), la lever dans `parse_question` et `validate_question`, et n'intercepter qu'elle pour renvoyer 400. Construire le graphe et les réglages hors du `try` du client, ou les envelopper comme erreurs internes. Ajouter un test « configuration invalide → 500 générique ».
- **Alternative :** valider la configuration à l'import du module (échec du démarrage à froid, visible en `Init error`) plutôt qu'à la première requête. Avantages : un échec franc et tôt. Inconvénients : la route de santé n'est plus servie tant que la configuration est fausse. Effort : S. Impact sur les autres dimensions : security + (pas de fuite de message interne), operational-excellence + (classification juste des erreurs).

### [MEDIUM] MNT-F4 — L'ingestion destructive et les adaptateurs de base ne sont pas testés, et la couverture n'est pas mesurée
- **Preuve :** `src/rag_app/ingest.py:38-61` (`ingest_s3vectors` : contrôle de dimension, détection des doublons, **suppression des vecteurs obsolètes** `store.delete(ids=obsolete)`, aucun test) ; `src/rag_app/store.py:85-123` (`S3VectorsArticleStore` : sur-échantillonnage, recherche filtrée, non testés ; seules les fonctions utilitaires le sont, `tests/test_store.py:1-33`) ; `src/rag_app/providers.py:13-48` (aucun test) ; `pyproject.toml:30-32` (pas de `pytest-cov`), aucune mesure de couverture en CI (`.pre-commit-config.yaml:44-51`).
- **Impact :** la seule opération qui **supprime** des données de production (la purge des vecteurs obsolètes) repose sur une différence d'ensembles qui n'a jamais été testée. Une régression du calcul d'identifiants (`vector_id`) ou de la pagination pourrait vider l'index. Sans mesure de couverture, la part réellement couverte du paquet reste inconnue.
- **Recommandation :** tester `ingest_s3vectors` avec une doublure du client (`get_index`, `get_paginator`, `add_documents`, `delete`) : mauvaise dimension → erreur, identifiants en double → erreur, seules les clés obsolètes supprimées. Tester `S3VectorsArticleStore.search` (k × 2, puis k premiers). Ajouter `pytest-cov` avec un seuil plancher (par exemple `--cov=rag_app --cov-fail-under=80`).
- **Alternative :** utiliser `botocore.stub.Stubber` ou `moto` (si S3 Vectors est pris en charge) plutôt qu'une doublure écrite à la main. Avantages : contrat d'API vérifié. Inconvénients : une dépendance de test en plus, et la prise en charge de S3 Vectors par moto est incertaine. Effort : M. Impact sur les autres dimensions : reliability +.

### [LOW] MNT-F5 — Duplication qui amplifie les changements entre la CI et les scripts
- **Preuve :** liste des fichiers de l'image écrite deux fois, `scripts/push-image.sh:11` et `.github/workflows/deploy-dev.yml:51` (en plus de la liste d'autorisation `.dockerignore:3-7`) ; logique de construction et d'envoi de l'image (lecture SSM, connexion à ECR, `docker buildx … --provenance=false --sbom=false`) dupliquée, `scripts/push-image.sh:18-26` et `.github/workflows/deploy-dev.yml:62-79` ; constantes de CI répétées, `.github/workflows/pull-request.yml:17-20` et `.github/workflows/deploy-dev.yml:23-26` ; phrase de refus définie 5 fois (`src/rag_app/agent.py:23`, `agentic_rag.py:37`, `judge.py:54`, `tool_agent.py:72`, `query.py:39`).
- **Impact :** ajouter un fichier à l'image (par exemple un module hors de `src/rag_app`) demande trois modifications cohérentes. Un oubli dans `deploy-dev.yml:51` empêche la construction de la nouvelle image sans aucune erreur. Les doublons entre le laboratoire et le paquet sont assumés par l'ADR-0036 et le laboratoire est figé : ils pèsent peu.
- **Recommandation :** faire appeler `scripts/push-image.sh` (paramétré par l'étiquette) par la CI, ou définir la liste des fichiers de l'image à un seul endroit (un fichier lu par les deux) ; centraliser les versions d'outils (variables de dépôt GitHub ou action composite).
- **Alternative :** aucune nécessaire, le coût actuel est faible.

### [LOW] MNT-F6 — Versions d'outils de CI non suivies ; dépendances du laboratoire vulnérables installées sur les exécuteurs de CI
- **Preuve :** `.github/workflows/pull-request.yml:33` et `.github/workflows/deploy-dev.yml:123` (`setup-uv` figé sur `"0.13.0"`), contre `Dockerfile:13` (uv `0.13.4`, mis à jour pour l'avis GHSA-hq85-5cpj-mr62 cité dans `docs/adr/0059-dependances-a-jour-et-sures-dependabot-pip-audit.md:53`) ; dette reconnue dans `docs/adr/0059-dependances-a-jour-et-sures-dependabot-pip-audit.md:48` ; `_context/scans/pip-audit-all.txt` (chromadb 1.5.9 : 5 avis, aucun correctif disponible) ; `pyproject.toml:35` (groupes par défaut `dev`, `local`, `lab`) installés par `uv sync --frozen` (`.github/workflows/pull-request.yml:53`, `.github/workflows/deploy-dev.yml:129`), alors que le job d'évaluation n'a besoin que de boto3.
- **Impact :** dérive de versions entre le poste, la CI et l'image ; le job `evaluate` (qui endosse le rôle de déploiement) installe Chroma et Ollama sans en avoir besoin, ce qui élargit la surface et le temps d'installation. L'image de production n'est pas touchée.
- **Recommandation :** aligner uv dans les workflows (0.13.4) ; utiliser `uv sync --frozen --no-default-groups --group dev` (ou un groupe `ci`) dans les jobs qui n'ont pas besoin du laboratoire ; relever les versions des workflows à la P7, comme prévu.
- **Alternative :** Renovate, qui suit les versions écrites dans les workflows (option déjà écartée par l'ADR-0059 au profit de Dependabot). Effort : S.

### [LOW] MNT-F7 — Dérives mineures de documentation et démarrage rapide limité au laboratoire
- **Preuve :** `docs/README.md:8` (« Les 56 décisions », alors que l'index en compte 59 : `docs/adr/README.md:67`) ; `pyproject.toml:4` (« avec LangChain, Ollama et Chroma », la production étant Bedrock et S3 Vectors) ; `src/rag_app/__init__.py:6-11` (liste des modules sans `handler` ni `tracing`) ; `src/rag_app/config.py:7-8` et `src/rag_app/providers.py:27` (exemple `eu.anthropic.claude-haiku-5-5`, alors que le modèle déployé est Haiku 4.5, ADR-0038, cf. `serve_web.py:7`) ; `README.md:18-28` (démarrage rapide uniquement pour le laboratoire, rien sur la boucle de développement de production) ; `pre-commit install` documenté seulement dans le journal, `APPRENTISSAGE.md:2589`.
- **Impact :** un contributeur ou un lecteur de la démo publique ne trouve pas dans le README comment installer les hooks, lancer les tests du paquet, construire l'image ou suivre le flux GitOps. Les exemples de docstring orientent vers un modèle non disponible.
- **Recommandation :** ajouter au README une section « Développement du paquet de production » : `uv sync`, `pre-commit install`, `uv run pytest`, `python -m rag_app.handler`, flux PR → `image_tag` ; corriger les quatre dérives citées.
- **Alternative :** un `CONTRIBUTING.md` court, avec un lien depuis le README. Effort : S.

### [LOW] MNT-F8 — Racine encombrée : 28 scripts Python du laboratoire mêlés aux points d'entrée utilisés par la production, avec des modules homonymes
- **Preuve :** 28 fichiers `*.py` à la racine (`_context/files.txt`), dont trois sont utilisés hors du laboratoire : `evaluate.py` et `call_api.py` (CI, `.github/workflows/deploy-dev.yml:133`), `serve_web.py` (importe le paquet, `serve_web.py:18`) ; modules homonymes `config.py` / `src/rag_app/config.py` et `ingest.py` / `src/rag_app/ingest.py` ; tableau de structure du README qui mélange les deux mondes, `README.md:34-54`.
- **Impact :** la frontière laboratoire/production n'est lisible qu'après lecture du README ou de l'ADR-0036. Les homonymes créent un risque de confusion à l'import (`from config import …` à la racine, `from rag_app.config import …` dans le paquet). Les tags `v1` à `v4` préservent déjà l'historique, ce qui réduit l'intérêt de garder ces scripts à la racine.
- **Recommandation :** déplacer le laboratoire dans `lab/`, en gardant les tags pour les liens du journal, ou au minimum regrouper les outils utilisés par la production dans `tools/` ou `scripts/`. Renvoi vers 09-modularity pour la frontière de modules.
- **Alternative :** conserver la racine telle quelle et préfixer les fichiers du laboratoire, ou ajouter un `lab/README.md` d'aiguillage. Effort : S-M.

### [LOW] MNT-F9 — Les tests du paquet ne s'exécutent pas avec les dépendances de production
- **Preuve :** `pyproject.toml:35` (`default-groups = ["dev", "local", "lab"]`) ; `.github/workflows/pull-request.yml:53` (`uv sync --frozen`, tous les groupes) ; `Dockerfile:28` (l'image n'installe que `--no-default-groups`) ; `Dockerfile:37` (`compileall` compile sans importer).
- **Impact :** un import ajouté dans `rag_app` vers un paquet des groupes `local` ou `lab` passerait les tests et la construction de l'image, puis échouerait au démarrage de la Lambda. Il ne serait détecté qu'après le déploiement, par le garde-fou d'évaluation.
- **Recommandation :** ajouter une étape d'import sous les dépendances de production, par exemple `uv run --no-default-groups --with pytest python -c "import rag_app.handler"`, ou un test de fumée dans l'image construite (`docker run … python -c "import rag_app.handler"`).
- **Alternative :** aucune nécessaire.

### [INFO] MNT-F10 — Les tests importent les doublures depuis `conftest`
- **Preuve :** `tests/test_agent.py:5`, `tests/test_handler.py:9`, `tests/test_store.py:3`, `tests/test_tracing.py:12` (`from conftest import …`).
- **Impact :** ce mode d'import fonctionne grâce au mode d'importation par défaut de pytest (`prepend`), mais il n'est pas recommandé. Il cassera si l'on passe à `--import-mode=importlib`.
- **Recommandation :** déplacer `FakeStore`, `FakeChatModel` et `make_doc` dans `tests/fakes.py` (ou les exposer en fixtures).

## Grille de critères

| id | critère | verdict | preuve |
|----|---------|---------|--------|
| MNT-01 | Tests automatisés couvrant de façon significative la logique centrale | Partial | `tests/test_agent.py:8-75`, `tests/test_handler.py:31-107`, `tests/test_chunking.py:1-49` ; lacunes : `src/rag_app/ingest.py:38-61`, `src/rag_app/store.py:85-123`, `evaluate.py:207-215`, pas de mesure de couverture |
| MNT-02 | Code lisible : nommage clair, style cohérent, fonctions de taille raisonnable | Met | `src/rag_app/agent.py:43-82`, `src/rag_app/store.py:23-44`, `src/rag_app/handler.py:84-120` |
| MNT-03 | Linter et formateur configurés et imposés (contrôle en CI) | Partial | Terraform et workflows imposés : `.pre-commit-config.yaml:24-41`, `.github/workflows/pull-request.yml:57` ; Python et JS : aucun (`.pre-commit-config.yaml:1-63`) |
| MNT-04 | Documentation présente et à jour (README, installation, architecture, commentaires) | Met | `README.md:1-58`, `docs/adr/README.md:67`, `docs/architecture/08-application-rag-app.md:1-74`, `docs/roadmap-production.md:9-16` ; dérives mineures (MNT-F7) |
| MNT-05 | Faible complexité (pas de fonctions énormes ou très imbriquées) | Met | Analyse AST : fonction la plus longue du paquet, 37 lignes (`src/rag_app/chunking.py:100`) ; complexité approchée ≤ 15 (`src/rag_app/chunking.py:67`) ; `src/rag_app/handler.py:123` (34 lignes) |
| MNT-06 | Dépendances figées, maintenues, ni obsolètes ni vulnérables | Partial | `uv.lock`, `Dockerfile:13`, `Dockerfile:16`, `.github/dependabot.yml:8-64`, `_context/scans/pip-audit-prod.txt` (0) ; lacunes : `.github/workflows/pull-request.yml:33`, `_context/scans/pip-audit-all.txt` (chromadb) |
| MNT-07 | Erreurs traitées explicitement et de façon cohérente ; pas d'échec silencieux | Partial | `src/rag_app/handler.py:137-149`, `src/rag_app/tracing.py:56-71` (désactivation explicite et journalisée) ; défaut : `src/rag_app/handler.py:141-143` combiné à `src/rag_app/store.py:96-97`, `evaluate.py:133` |
| MNT-08 | Faible duplication ; changements localisés | Partial | Doublons lab/prod assumés (`docs/adr/0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md:37`) ; amplification : `scripts/push-image.sh:11` / `.github/workflows/deploy-dev.yml:51`, `scripts/push-image.sh:18-26` / `.github/workflows/deploy-dev.yml:62-79` |
| MNT-09 | Conventions de projet cohérentes (structure, configuration, motifs) | Partial | Paquet cohérent (`src/rag_app/__init__.py:1-12`, `pyproject.toml:37-43`) ; outils de production à la racine, couplés au lab (`evaluate.py:24`), homonymes `config.py` / `src/rag_app/config.py` |
| MNT-10 | Pas de code mort, de grands blocs commentés ni de TODO laissés à l'abandon | Met | grep TODO/FIXME/XXX/HACK et code commenté : 0 résultat ; laboratoire conservé volontairement (`docs/adr/0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md:37`) |
| MNT-11 | Tests rapides et déterministes, exécutables en local et en CI | Met | `_context/scans/pytest.txt` (50 en 0,58 s) ; `tests/conftest.py:53-55` (`_env_file=None`) ; `.pre-commit-config.yaml:44-51` ; `.github/workflows/pull-request.yml:57` |
| MNT-12 | Typage et analyse statique exploités quand le langage le permet | Partial | Annotations et Protocol : `src/rag_app/store.py:17-20`, `src/rag_app/config.py:27-60`, `src/rag_app/agent.py:43-85` ; aucun vérificateur de types ni linter Python (`pyproject.toml:30-32`) |

Calcul : Σ(crédit × poids) = 1,0 + 1,5 + 0,5 + 1,0 + 1,5 + 0,5 + 0,5 + 0,5 + 0,5 + 0,5 + 1,0 + 0,5 = 9,5 ; Σ poids = 13,5 ; score = 100 × 9,5 / 13,5 = 70,4, arrondi à **70**, soit la maturité **3 (Defined)**.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Ajouter `ruff` (lint et format) en hook pre-commit, puis `mypy` ou `pyright` sur `src/rag_app` (MNT-F1) | S |
| P1 | Remplacer `except ValueError` par une exception métier `BadRequest` ; tester « configuration invalide → 500 » (MNT-F3) | S |
| P1 | Extraire et tester la logique du garde-fou (`gate`, métriques) et retirer l'import de `config` du laboratoire (MNT-F2) | S |
| P2 | Tester `ingest_s3vectors` (purge des obsolètes, dimension, doublons) et `S3VectorsArticleStore` ; ajouter `pytest-cov` avec un seuil (MNT-F4) | M |
| P2 | Ajouter une étape « import sous dépendances de production » en CI (MNT-F9) | S |
| P2 | Aligner uv (0.13.4) dans les workflows ; limiter `uv sync` aux groupes nécessaires (MNT-F6) | S |
| P3 | Section « Développement du paquet » dans le README ; corriger les dérives (MNT-F7) | S |
| P3 | Une seule source pour la liste des fichiers de l'image et la construction de l'image (MNT-F5) | S |
| P3 | Déplacer le laboratoire dans `lab/`, ou les outils de production dans `tools/` (MNT-F8, renvoi 09) | M |
| P3 | Déplacer les doublures de test dans `tests/fakes.py` (MNT-F10) | S |

## Notes et hypothèses

- Mode statique, sans appel AWS. `ruff`, `radon` et `coverage` ne sont pas installés (`_context/tools.txt`) et n'ont pas été installés. La complexité a été approchée par un script AST en lecture seule, qui compte les branches et les compréhensions et surestime donc légèrement. La couverture de tests est estimée par lecture : il manque une mesure instrumentée, d'où la confiance « medium ».
- Les scripts du laboratoire (V1-V4) n'ont été qu'échantillonnés (`evaluate.py`, `call_api.py`, `config.py`, `serve_web.py` lus en entier ; les autres par grep). Leur doublon avec le paquet est une décision documentée (ADR-0036) : il n'est pas pénalisé en soi, seulement là où il crée un couplage actif avec la production (MNT-F2, MNT-F8).
- `APPRENTISSAGE.md` (4 102 lignes) a été parcouru par mots-clés seulement.
- Renvois : MNT-F3 recoupe la sécurité (fuite d'un message interne) et l'exploitation (classification 4xx/5xx) ; MNT-F6 recoupe la sécurité (dépendances vulnérables hors image) ; MNT-F8 et MNT-F2 recoupent 09-modularity (frontière lab/prod). Ces constats sont comptés ici une seule fois.
- Le contenu de `.env` n'a pas été lu ; `.env.example` a été consulté avec ses valeurs masquées.
