# Architecture — Audit

**Score :** 81/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Cette dimension juge la conception d'ensemble : adéquation du style architectural au problème, frontières et responsabilités des composants, flux et propriété des données, modes d'intégration, cohérence, placement de l'état, préoccupations transverses, documentation (C4/ADR) et sa fidélité au code, sobriété de la conception, domaines de défaillance, cohérence technologique et extensibilité.

Hors périmètre (renvois) : granularité interne des modules → **Modularité (09)** ; mécanique de couplage entre composants → **Découplage (10)** ; tenue en charge → **Scalabilité (11)** ; détails sécurité / fiabilité → **02 / 03** ; conventions Terraform → **08**.

Cible : `src/rag_app/`, `infra/`, `Dockerfile`, `.github/workflows/`, `scripts/`, `web/`, `docs/architecture/`, `docs/adr/0021-0059`, `docs/roadmap-production.md`, plus `evaluate.py` et `call_api.py` (utilisés par la CI). Les scripts du laboratoire (V1-V4) sont hors périmètre de production ; seul leur effet sur la lisibilité et les frontières du dépôt est jugé.

Référentiels : AWS Architecture Center / Serverless Lens (API synchrone serverless, origine privée derrière CDN), modèle C4 (contexte, conteneurs, composants), ADR (Nygard), architecture évolutive, 12-factor (configuration, processus sans état), multi-comptes AWS (« un compte par environnement » comme frontière d'isolation recommandée).

## Points forts

- **Style serverless synchrone adapté et justifié** : Lambda (image) derrière Function URL IAM, appelée seulement par CloudFront via OAC. Les options écartées sont chiffrées (API Gateway redondant, Fargate + ALB à ≈ 25-40 €/mois, AgentCore). — _preuve : `docs/adr/0024-aws-lambda-image-conteneur-exposee-par-une-function-url-derr.md:13-21`, `infra/modules/rag-api/main.tf:134-137`, `infra/modules/frontend/main.tf:219-235`_
- **Couches Terraform à états séparés reliées par des contrats SSM explicites**, jamais par `terraform_remote_state`. Chaque couche publie et lit des clés nommées `/rag/<env>/<couche>/<clé>`. — _preuve : `infra/envs/dev/data/main.tf:18-39`, `infra/envs/dev/app/main.tf:11-27`, `infra/envs/dev/edge/main.tf:10-17`, `infra/envs/dev/observability/main.tf:4-22`_
- **Cohérence index ↔ modèle d'embedding portée par le contrat** : la couche data publie `embedding-model` (« l'index n'est valable que pour ce modèle ») et la couche app en dérive `RAG_EMBEDDING_MODEL` et les droits IAM. Ce couplage sémantique est ainsi traité explicitement. — _preuve : `infra/envs/dev/data/main.tf:27`, `infra/envs/dev/app/main.tf:47-52`, `infra/envs/dev/app/main.tf:72`_
- **Paquet applicatif aux responsabilités nettes, avec injection des dépendances** : `config` (12-factor), `providers` (seul endroit qui connaît le fournisseur), `store` (interface `ArticleStore` en `Protocol`), `agent` (construit à partir de dépendances injectées), `handler` (volontairement fin). — _preuve : `src/rag_app/config.py:1-4`, `src/rag_app/providers.py:1-5`, `src/rag_app/store.py:17-20`, `src/rag_app/agent.py:85-86`, `src/rag_app/handler.py:7-8`_
- **Processus sans état** : l'état métier est dans S3 Vectors et SSM. Seul un cache par environnement d'exécution (graphe, client de traçage) est gardé, ce qui est volontaire et documenté. — _preuve : `src/rag_app/handler.py:34-53`_
- **Préoccupations transverses traitées de façon homogène** : configuration `RAG_*` unique, journaux JSON sans contenu des questions, traces LangFuse masquées, `default_tags` dans chaque couche, droits IAM au plus juste. — _preuve : `src/rag_app/handler.py:151-155`, `src/rag_app/tracing.py:21-23`, `infra/envs/dev/app/providers.tf:4-12`, `infra/modules/rag-api/main.tf:42-87`_
- **Déploiement reproductible et traçable** : l'image est désignée par commit (GitOps `image_tag`), résolue en empreinte, et chaque couche est appliquée à partir d'un plan enregistré. — _preuve : `infra/envs/dev/app/terraform.tfvars:1-2`, `infra/envs/dev/app/main.tf:29-34`, `infra/envs/dev/app/main.tf:46`, `scripts/apply-layer.sh:20`, `scripts/apply-layer.sh:37`_
- **Ingestion idempotente** : identifiants déterministes, mise à jour par identifiant, suppression des vecteurs obsolètes et contrôle de la dimension. — _preuve : `src/rag_app/store.py:79-82`, `src/rag_app/ingest.py:38-61`_
- **Défense en profondeur cohérente de bout en bout** : WAF, origine verrouillée, plafond d'exécutions, limites dans le code, budget et coupe-circuit. — _preuve : `infra/envs/dev/app/terraform.tfvars:4-6`, `src/rag_app/agent.py:47-54`, `src/rag_app/config.py:47-50`, `infra/modules/budget-guard/main.tf:117-143`_
- **Patrons d'extension prévus** : nouveau fournisseur ou nouvelle base via les fabriques, nouveau point d'entrée sans toucher au paquet (ADR-0039 « réversible »), modules indépendants de l'environnement et du compte. — _preuve : `src/rag_app/store.py:126-129`, `docs/adr/0039-point-d-entree-lambda-gestionnaire-simple-sans-streaming.md:25`, `infra/modules/vector-store/main.tf:1-2`, `infra/modules/rag-api/main.tf:1-2`_
- **Corpus de décisions riche et tenu** : 59 ADR indexés, avec un statut « Remplacé par » quand une décision change. — _preuve : `docs/adr/README.md:3`, `docs/adr/README.md:10-14`_

## Faiblesses / constats

### [MEDIUM] ARC-F1 — La documentation d'architecture de production ne décrit plus le système livré

- **Preuves :**
  - `docs/architecture/07-production-aws.md:3` : le document se dit encore « **cible** (à construire) », de même que `docs/architecture/README.md:13`, alors que P0 à P6 sont terminées (`docs/roadmap-production.md:7-16`).
  - `docs/architecture/07-production-aws.md:71` annonce une « réponse (streaming possible) », mais `infra/modules/rag-api/main.tf:137` (`invoke_mode = "BUFFERED"`) et l'ADR-0039 l'excluent.
  - `docs/architecture/07-production-aws.md:70` décrit une trace « (asynchrone) », mais le code vide le tampon de façon synchrone avant de répondre (`src/rag_app/handler.py:147-149`, `src/rag_app/tracing.py:51-53`).
  - `docs/architecture/07-production-aws.md:165-172` : la CI y est décrite par « Fusion dans main → … Évaluation experiment.py ». En réalité, le déploiement se fait sur un push sur `develop` et la porte de qualité est `evaluate.py lambda --gate` (`.github/workflows/deploy-dev.yml:9-11`, `.github/workflows/deploy-dev.yml:133`). Même écart dans `docs/roadmap-production.md:137-138`.
  - `docs/architecture/07-production-aws.md:129-137` : la liste des modules omet `budget-guard`, et le schéma des couches (`:142-145`) n'a pas l'arête edge → observability, alors que `infra/envs/dev/observability/main.tf:9-12` lit le contrat edge.
  - `docs/architecture/08-application-rag-app.md:7-20` omet le module `tracing`, et l'en-tête `src/rag_app/__init__.py:6-11` omet `handler` et `tracing`. L'exemple de `src/rag_app/config.py:7-8` cite encore des modèles qui ne sont pas ceux retenus (ADR-0037/0038).
- **Impact :** les ADR sont exacts, mais la vue de synthèse, celle qu'un relecteur ou un futur exploitant lit en premier, induit en erreur sur trois points structurants : le mode de réponse, le chemin critique de traçage et le flux de promotion. Le risque est de concevoir P7 (prod, promotion manuelle) sur un schéma périmé.
- **Recommandation :** passer `07-production-aws.md` au statut « réalisé (dev), cible (prod) ». Corriger les schémas de réponse, de traçage, de CI (develop → dev → garde-fou → PR vers main → prod) et l'organisation Terraform (ajouter `budget-guard` et l'arête edge → observability). Compléter `08` avec `tracing`. Ajouter à la checklist des PR une case « schéma d'architecture mis à jour » quand `infra/` ou `src/rag_app/` changent de structure.
- **Solution alternative :** générer une partie des vues depuis le code, par exemple un graphe des couches et contrats SSM tiré de `infra/envs/*/main.tf` par un petit script en pre-commit. Avantage : aucune dérive sur la topologie. Inconvénient : outillage à maintenir, et les vues dynamiques restent manuelles. Effort : M.

### [MEDIUM] ARC-F2 — Un seul compte forme un domaine de défaillance commun à dev et prod ; le garde-fou du compte entier est rangé dans une couche dev

- **Preuves :**
  - `docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13` et `:24-25` : un seul compte, isolation « seulement logique ».
  - `docs/roadmap-production.md:9` : Bedrock est suspendu **sur le compte** depuis le 2026-10-19. C'est un incident réel au niveau du compte, qui aurait arrêté dev et prod ensemble.
  - `infra/envs/dev/observability/main.tf:37-47` : le budget porte sur tout le compte, mais il est déclaré dans la couche `envs/dev/observability`. Le coupe-circuit ne protège que `rag-dev-api` (`protected_role_names = [local.api["role-name"]]`).
  - `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:41` prévoit de le déplacer en P7.
  - `.github/workflows/deploy-dev.yml:6` : la couche observability n'est pas appliquée par la CI.
  - `docs/roadmap-production.md:38` : AWS Organizations et Identity Center sont déjà activés.
- **Impact :** avec la prod à venir et les mêmes modules, plusieurs défaillances toucheraient les deux environnements à la fois : quotas Lambda et Bedrock, une suspension de compte, une dérive de coût en dev, une politique IAM trop large. Comme le coupe-circuit est déclaré dans une couche « dev », son cycle de vie (destruction de dev, `terraform destroy` de la couche) est lié à un environnement alors qu'il protège le compte. Le risque est accepté et documenté, d'où la sévérité Medium et non High. Il y a toutefois un précédent concret (la suspension Bedrock), et le coût de la séparation est quasi nul puisque Organizations est déjà en place.
- **Recommandation :** en P7, au minimum, créer une couche de compte (`infra/account/` ou `infra/shared/`) qui porte le budget, le coupe-circuit et ses rôles protégés (dev et prod), alimentée par les contrats `/rag/<env>/api/role-name`. À privilégier : un compte prod distinct dans l'organisation existante (les modules sont déjà indépendants du compte, cf. ADR-0028). Les couches `envs/prod/*` pointent alors vers un autre compte et un autre bucket d'état.
- **Solution alternative :** compte prod séparé et SCP de garde (régions UE, interdiction de désactiver le budget).
  - Avantages : vraie frontière de blast radius, quotas et suspension isolés, budget par compte.
  - Inconvénients : un second backend d'état, des rôles OIDC par compte, Cost Explorer à activer sur le nouveau compte (`docs/adr/0054-…md:23`).
  - Effort : M.
  - Impact sur les autres piliers : fiabilité +, sécurité +, coût neutre, excellence opérationnelle légèrement −.

### [MEDIUM] ARC-F3 — Le contenu de l'index est géré à la main, hors du pipeline, et l'index n'est pas versionné

- **Preuves :**
  - `infra/envs/dev/data/main.tf:11-12` : le nom de l'index (`"constitution-articles"`) est fixe et la dimension vient d'une variable. Celle-ci n'est « pas modifiable après création » (`infra/modules/vector-store/variables.tf:17`) : changer de modèle d'embedding ou de dimension **remplace** donc l'index sur place.
  - `src/rag_app/ingest.py:44-48` : le contrôle porte sur la dimension seulement. Le modèle utilisé pour ingérer vient de la variable d'environnement de l'opérateur (`src/rag_app/config.py:29`), pas du contrat `/rag/<env>/vector-store/embedding-model` lu par la Lambda (`infra/envs/dev/app/main.tf:47`).
  - `.github/workflows/deploy-dev.yml:101-108` : la CI applique data → app → edge, mais aucune étape ne (ré)alimente l'index.
- **Impact :** la structure de l'index appartient à Terraform, son contenu à une commande manuelle. Changer de modèle (prévu en P7, cf. Claude 5.5, ou une variante d'embedding) produirait un index **vide** jusqu'à une ingestion manuelle, avec une interruption du service. Le garde-fou d'évaluation la détecterait, mais après le déploiement. Un opérateur pourrait aussi ingérer avec un modèle de même dimension mais différent de celui du contrat : les résultats seraient faux en silence. Les deux côtés du flux de données n'ont pas un propriétaire unique.
- **Recommandation :**
  1. Faire lire le modèle **depuis le contrat SSM** par `rag_app.ingest` en mode s3vectors, et refuser un modèle différent.
  2. Versionner l'index (`constitution-articles-<modèle>-v<n>`) et publier l'index **actif** dans le contrat. On crée le nouvel index, on l'ingère, puis on bascule le contrat, sans interruption (bleu/vert).
  3. Ajouter une étape d'ingestion idempotente (ou au moins une vérification « index non vide, nombre attendu = 146 ») dans `deploy-dev` après la couche data.
- **Solution alternative :** une Lambda ou un job d'ingestion déclenché par le dépôt du PDF dans S3.
  - Avantage : le contenu devient piloté par les données.
  - Inconvénients : un composant de plus, sur-dimensionné pour un corpus statique de 146 articles. La recommandation ci-dessus suffit.
  - Effort : S à M.
  - Impact sur les autres piliers : fiabilité +, excellence opérationnelle +.

### [MEDIUM] ARC-F4 — La frontière laboratoire / production est floue à la racine : le garde-fou de production dépend du laboratoire

- **Preuves :**
  - `evaluate.py:24` importe au chargement le module du laboratoire (`from config import COLLECTION_ARTICLES, K`, défini dans `config.py:1-30` à la racine).
  - `evaluate.py:126` dépend de `call_api.py`, lui aussi à la racine.
  - `.github/workflows/deploy-dev.yml:128-133` : la CI installe par `uv sync --frozen` les groupes par défaut, c'est-à-dire `dev`, `local` et `lab` (`pyproject.toml:35`), donc Chroma, Ollama et les dépendances du laboratoire, uniquement pour exécuter la porte de qualité.
  - Aucun test ne couvre `gate()` (`evaluate.py:207-216`) : `grep evaluate|call_api tests/` ne trouve rien.
  - Le README mêle les deux mondes dans un seul tableau (`README.md:32-54`), et 28 scripts `.py` cohabitent à la racine avec ces deux outils de production.
- **Impact :** l'ADR-0036 affirme une séparation (« le laboratoire n'évolue plus », `docs/adr/0036-…md:37`), mais l'outil qui bloque la promotion vers la prod en dépend. Toucher au laboratoire (renommer `config.py`, retirer le groupe `lab`) casserait la porte de qualité. La surface de dépendances du job de déploiement grossit aussi : c'est sur ce groupe que pip-audit signale chromadb. Enfin, un nouvel arrivant distingue mal ce qui fait partie du système.
- **Recommandation :** déplacer le client signé et l'évaluation de la Lambda dans le paquet (par exemple `rag_app/evaluation.py`, ou un module `tools/` séparé). Les seuils et le jeu `eval_questions.json` en deviennent des données. Exécuter la porte avec `uv sync --frozen --no-default-groups --group dev`. Garder `evaluate.py` comme façade pour les modes du laboratoire. Ajouter un test de `gate()`. À terme, ranger le laboratoire dans `lab/` (au prix de liens à corriger dans `APPRENTISSAGE.md`, que l'ADR-0036 a voulu éviter : à arbitrer).
- **Solution alternative :** garder les fichiers à la racine mais supprimer l'import de haut niveau (`K` en valeur locale par défaut) et isoler un groupe `eval`. Changement minimal, mais la frontière reste implicite. Effort : S.

### [LOW] ARC-F5 — La porte de qualité valide l'origine et non le chemin public

- **Preuves :** `call_api.py:27-30` lit `/rag/<env>/api/function-url` et signe vers le service `lambda`. `evaluate.py:117-131` utilise ce client. Le chemin public (CloudFront → WAF → OAC → en-tête `x-amz-content-sha256` calculé par le navigateur, `web/app.js:84-86`, et la politique de requête d'origine `infra/modules/frontend/main.tf:185-197`) n'est exercé par aucune étape automatisée. La vérification P4.4 a été faite à la main (`docs/roadmap-production.md:116`).
- **Impact :** une régression dans la couche edge passerait la porte : politique d'origine, règle WAF trop stricte, OAC, CSP de la page. Le composant est vérifié, pas le système tel que le visiteur l'utilise.
- **Recommandation :** ajouter après l'étape edge un test de fumée via l'URL CloudFront lue dans `/rag/<env>/edge/distribution-domain` : `GET /api/health` = 200, un `POST /api/ask` avec l'empreinte SHA-256, et un appel direct à la Function URL sans signature = 403. Cela reste largement sous la limite WAF de 30 requêtes par IP sur 5 minutes.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F6 — Un service SaaS tiers (LangFuse) est sur le chemin critique de chaque réponse

- **Preuves :** `src/rag_app/handler.py:136-149` (`tracer.flush()` dans le `finally`, avant le retour) et `src/rag_app/tracing.py:51-53`.
- **Impact :** la latence et la disponibilité de LangFuse Cloud s'ajoutent à chaque réponse. Le traçage se désactive proprement si la configuration échoue (`src/rag_app/tracing.py:69-71`), mais un envoi lent n'est pas borné explicitement dans le code. Le choix est techniquement justifié (sur Lambda, l'environnement est gelé après la réponse), mais il n'est pas mesuré ni documenté comme compromis dans un ADR (le schéma dit même « asynchrone », cf. ARC-F1).
- **Recommandation :** mesurer le coût du `flush` (champ `flush_ms` dans le journal `answered`), borner le délai d'export du client, et consigner le compromis dans l'ADR-0055. Si l'impact se révèle notable, envisager une extension Lambda ou l'envoi OTLP différé.
- **Solution alternative :** aucune nécessaire à ce stade.

### [INFO] ARC-F7 — Une ressource de la couche app voit ses autorisations gérées par la couche edge

- **Preuves :** `infra/modules/frontend/main.tf:217-235` (les `aws_lambda_permission` de la fonction créée dans `infra/envs/dev/app`) et l'ordre imposé `.github/workflows/deploy-dev.yml:101-108`.
- **Impact :** le choix est cohérent, car l'autorisation dépend de l'ARN de la distribution. Mais si la fonction est recréée dans app, ses autorisations disparaissent jusqu'à la réapplication d'edge. La CI applique l'ordre correctement ; une application manuelle de la seule couche app ne le ferait pas.
- **Recommandation :** documenter cette dépendance inverse dans l'ADR-0050 et dans le README de la couche app, ou ajouter un `lifecycle { prevent_destroy }`, ou un avertissement sur `function_name`.
- **Solution alternative :** aucune. L'approche actuelle est appropriée.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| ARC-01 | Style architectural adapté au problème et justifié (poids 1,5) | Met | `docs/adr/0024-…md:13-21`, `docs/adr/0021-…`, `infra/modules/rag-api/main.tf:96-138` |
| ARC-02 | Frontières de composants nettes, responsabilités uniques (1,5) | Partial | Paquet et couches nets (`src/rag_app/__init__.py:6-11`, `infra/envs/dev/*/main.tf`) ; frontière laboratoire/production floue (`evaluate.py:24`, `.github/workflows/deploy-dev.yml:128-133`, `pyproject.toml:35`), ARC-F4 |
| ARC-03 | Flux et propriété des données explicites, sans état partagé ambigu (1,5) | Partial | Contrats SSM (`infra/envs/dev/data/main.tf:21-39`, `infra/envs/dev/app/main.tf:11-27`) ; contenu de l'index hors pipeline, modèle d'ingestion non tiré du contrat (`src/rag_app/ingest.py:44-48`, `infra/envs/dev/data/main.tf:11-12`), ARC-F3 |
| ARC-04 | Modes d'intégration appropriés (1,0) | Met | Synchrone, sans tampon, justifié (`docs/adr/0039-…md:11-25`, `infra/modules/rag-api/main.tf:137`) ; contrats SSM entre couches ; remarque ARC-F6 |
| ARC-05 | Cohérence et idempotence entre frontières (1,0) | Met | `src/rag_app/ingest.py:38-61`, `src/rag_app/store.py:79-82`, `scripts/apply-layer.sh:20-37`, `infra/envs/dev/app/main.tf:29-34` |
| ARC-06 | Absence d'état / placement de l'état délibéré (1,0) | Met | `src/rag_app/handler.py:34-53`, `src/rag_app/store.py:85-106` |
| ARC-07 | Préoccupations transverses homogènes (1,0) | Met | `src/rag_app/config.py:18-60`, `src/rag_app/handler.py:56-59`, `src/rag_app/tracing.py:21-23`, `infra/envs/dev/app/providers.tf:4-12`, `infra/modules/rag-api/main.tf:133-137` |
| ARC-08 | Conception documentée (schémas, ADR) et conforme au code (1,0) | Partial | 59 ADR (`docs/adr/README.md`) ; dérives `docs/architecture/07-production-aws.md:3`, `:70-71`, `:129-145`, `:165-172` ; `docs/roadmap-production.md:137-138`, ARC-F1 |
| ARC-09 | Pas de sur-ingénierie ni de complexité accidentelle (1,0) | Met | Pas d'API Gateway ni de VPC (`docs/adr/0024-…md:19`, `infra/modules/rag-api/main.tf:124`) ; couches justifiées par l'objectif « industrialisable » (`docs/adr/0027-…md:9-21`) ; double fournisseur et double base justifiés par le local (`docs/adr/0034-…`) |
| ARC-10 | Domaines de défaillance intentionnels (rayon d'impact) (1,0) | Partial | États par couche (`infra/envs/dev/app/backend.tf:1-9`), plafond (`infra/envs/dev/app/terraform.tfvars:4-6`), coupe-circuit ; mais compte unique (`docs/adr/0028-…md:24-25`, `docs/roadmap-production.md:9`) et budget du compte dans la couche dev (`infra/envs/dev/observability/main.tf:37-47`), ARC-F2 |
| ARC-11 | Choix technologiques cohérents et justifiés (1,0) | Met | Python 3.13 et uv partout (`Dockerfile:13-16`, `pyproject.toml:5`), Terraform seul outil d'IaC (`docs/adr/0027-…md:17-21`), AWS natif ; LangFuse justifié (`docs/adr/0055-…md:9-27`) |
| ARC-12 | Extensibilité sans refonte (1,0) | Met | `src/rag_app/providers.py:13-48`, `src/rag_app/store.py:17-20`, `src/rag_app/store.py:126-129`, `docs/adr/0039-…md:25`, modules indépendants de l'environnement (`infra/modules/vector-store/main.tf:1-2`) |

Calcul : Σ(crédit × poids) = 1,5 + 0,75 + 0,75 + 1 + 1 + 1 + 1 + 0,5 + 1 + 0,5 + 1 + 1 = 11,0 ; Σ poids = 13,5 ; score = 100 × 11,0 / 13,5 = **81** → maturité **4 (Managed)**.

## Améliorations prioritaires

| priorité | action | effort |
|----------|--------|--------|
| P1 | Avant P7, couche de compte pour le budget et le coupe-circuit, qui protège les rôles dev et prod ; décider d'un compte prod distinct dans l'organisation existante (ARC-F2) | M |
| P1 | Mettre à jour `docs/architecture/07-production-aws.md` (statut, réponse sans streaming, traçage synchrone, CI develop → dev → garde-fou → main → prod, `budget-guard`, arête edge → observability) et `08` (`tracing`) (ARC-F1) | S |
| P2 | `rag_app.ingest` lit le modèle dans le contrat SSM ; index versionné et index actif publié dans le contrat ; contrôle « index alimenté » dans `deploy-dev` (ARC-F3) | M |
| P2 | Sortir la porte de qualité du laboratoire (module du paquet ou `tools/`, groupe `eval`, test de `gate()`), sans le groupe `lab` en CI (ARC-F4) | S |
| P3 | Test de fumée par l'URL CloudFront après la couche edge (ARC-F5) | S |
| P3 | Mesurer et borner le `flush` LangFuse, consigner le compromis dans l'ADR-0055 (ARC-F6) | S |
| P4 | Documenter la dépendance edge → fonction de app (autorisations OAC) (ARC-F7) | S |

**État cible (synthèse de ARC-F2, F3 et F4) :**

```mermaid
flowchart TB
  subgraph org["AWS Organizations"]
    ACC["infra/account (par compte)<br/>budget + coupe-circuit<br/>rôles protégés dev/prod"]
    subgraph devacct["Compte dev"]
      Ddata["data : index vN + contrat active-index"] --> Dapp["app"] --> Dedge["edge"] --> Dobs["observability"]
    end
    subgraph prodacct["Compte prod"]
      Pdata["data"] --> Papp["app"] --> Pedge["edge"] --> Pobs["observability"]
    end
  end
  CI["deploy : data → ingestion idempotente → app → edge → test de fumée CloudFront → garde-fou (rag_app.evaluation)"] --> devacct
  CI -- "approbation manuelle" --> prodacct
```

## Notes et hypothèses

- Mode statique : aucun appel AWS. La conformité du déployé au code n'est pas vérifiée (on suppose « No changes », comme le documente la feuille de route).
- Lu intégralement : `src/rag_app/` (sauf `chunking.py`, jugé au pilier Modularité), les quatre couches `envs/dev/*`, `infra/shared/main.tf`, les modules `rag-api`, `frontend`, `budget-guard`, `vector-store` et une partie d'`observability`, les deux workflows, `scripts/apply-layer.sh`, `evaluate.py`, `call_api.py`, `Dockerfile`, `pyproject.toml`, `docs/architecture/07` et `08`, `docs/roadmap-production.md`, les ADR 0024, 0027, 0028, 0036 et 0039 (les autres ADR par recherche ciblée). `web-acl`, `github-oidc`, `container-registry` et `bootstrap` ont été survolés : ils relèvent surtout des piliers 02 et 08.
- Les scanners (checkov, tflint, actionlint) ne mesurent pas l'architecture. Leurs résultats propres (cf. `_context/scans/`) ne sont pas comptés ici.
- Doublons évités : la duplication à venir des racines `envs/prod/*` relève de Terraform (08) et Modularité (09) ; l'absence de retour arrière automatique après l'échec du garde-fou relève d'Excellence opérationnelle (01) et Fiabilité (03) ; l'ARN de compte écrit en dur dans `infra/envs/dev/edge/imports.tf:6` relève de Terraform (08).
- Contexte pris en compte sans complaisance : un budget de moins de 30 €/mois et une démo sans engagement de disponibilité justifient un compte unique et une seule région. ARC-F2 reste Medium, parce qu'un incident au niveau du compte s'est déjà produit et que la séparation ne coûte presque rien.
