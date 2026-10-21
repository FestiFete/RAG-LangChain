# Durabilité (Sustainability) — Audit

**Score :** 86/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre
Ce pilier évalue l'impact environnemental de la charge de travail : utilisation élevée des ressources réservées, absence de ressources allumées à vide, matériel et logiciels sobres (ARM/Graviton, serverless, modèles dimensionnés à la tâche), minimisation et cycle de vie des données, traitements bornés, choix de région, journaux proportionnés.
Hors périmètre : le coût en euros (pilier **05 Optimisation des coûts**, fortement corrélé, renvois par identifiant sans double notation) et la performance brute (pilier **04 Efficacité des performances**).
Périmètre de production audité : `src/rag_app/`, `infra/`, `Dockerfile`, `.github/`, `scripts/`, `web/`, plus `evaluate.py` et `call_api.py` (CI). Les scripts du laboratoire V1-V4 à la racine sont exclus.

Ancrage documentaire (serveur MCP AWS, documentation officielle) :
- SUS01-BP01 (région) : https://docs.aws.amazon.com/wellarchitected/latest/sustainability-pillar/sus_sus_region_a2.html
- SUS02-BP01 (capacité alignée sur la demande, serverless) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus_sus_user_a2.html
- SUS 3 (logiciel et architecture : tâches asynchrones, composants peu utilisés, code le plus consommateur) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus-03.html
- SUS 4 (gestion des données : cycle de vie, données redondantes) : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/sus-04.html
- SUS05-BP01 (minimum de matériel, dimensionnement) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus_sus_hardware_a2.html
- SUS05-BP02 (types de matériel au moindre impact, Graviton, configuration Lambda) : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sus_sus_hardware_a3.html
- GENSUS03 (modèles plus petits, inférence optimisée) : https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gensus03.html
- AGENTCOST02 (contexte et raisonnements répétés servis par un cache plutôt que régénérés) : https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentcost02.html
- Cohere Embed v4 (dimensions de sortie configurables de 256 à 1536) : https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-embed-v4.html

## Points forts
- **Calcul ARM64 (Graviton) partout où c'est possible** : architecture `arm64` par défaut, avec validation, dans le module ; image construite nativement sur un exécuteur ARM, sans émulation. _Preuves : `infra/modules/rag-api/variables.tf:21-30`, `Dockerfile:2`, `.github/workflows/deploy-dev.yml:31`, `docs/adr/0045-image-lambda-arm64-dependances-de-production-separees.md:17`_
- **Retour à zéro, aucune capacité allumée à vide** : Lambda sans *provisioned concurrency* (écartée explicitement), plafond de 1 exécution simultanée en dev ; base vectorielle S3 Vectors serverless plutôt qu'un cluster OpenSearch ou Aurora toujours allumé. _Preuves : `infra/modules/rag-api/main.tf:96-108`, `infra/envs/dev/app/terraform.tfvars:4-6`, `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:21,28`, `docs/adr/0023-amazon-s3-vectors-comme-base-vectorielle.md:20-21,26`_
- **Modèle de génération choisi par la mesure, le plus petit qui satisfait la qualité** : Haiku 4.5 retenu face à Sonnet 4.6, avec une qualité égale ou meilleure et des réponses 1,8 fois plus courtes (moins de tokens générés). C'est l'application directe de GENSUS03-BP01. _Preuves : `docs/adr/0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md:16-17,32,38`_
- **Traitements bornés à chaque niveau** : corps de requête limité à 4096 octets, question à 500 caractères, `max_tokens` toujours explicite (800), boucle agent ↔ outils plafonnée (`recursion_limit` = 10), `k` = 4 ; graphe et client de traçage construits une fois par environnement d'exécution et réutilisés. _Preuves : `src/rag_app/handler.py:26,34-53`, `src/rag_app/config.py:31,48-50`, `src/rag_app/agent.py:126-132`, `infra/envs/dev/app/main.tf:77-79`_
- **Protection contre la consommation abusive** : la règle WAF de limitation de débit par IP et le plafond de concurrence évitent de l'inférence GPU consommée pour rien. _Preuves : `infra/modules/web-acl/main.tf:42-53`, `infra/envs/dev/app/terraform.tfvars:6`_
- **Minimisation et cycle de vie des données** : journaux conservés 30 jours (exception checkov CKV_AWS_338 motivée par la minimisation) ; registre ECR avec expiration des images sans étiquette et 10 images au plus, partagé dev/prod (on promeut une image, on ne la reconstruit pas) ; anciennes versions de l'état Terraform expirées après 90 jours et envois multiparties abandonnés purgés ; ingestion idempotente (identifiants déterministes, suppression des vecteurs obsolètes, pas de doublon). _Preuves : `infra/modules/rag-api/main.tf:9-14`, `infra/modules/rag-api/variables.tf:66-70`, `infra/modules/container-registry/main.tf:8-10,26-54`, `infra/shared/main.tf:10-17`, `infra/bootstrap/main.tf:57-73`, `infra/bootstrap/variables.tf:13-17`, `src/rag_app/store.py:79-82`, `src/rag_app/ingest.py:50-60`, `_context/scans/checkov-skipped.txt:46`_
- **Image minimale** : seules les dépendances de production entrent dans l'image (`--no-default-groups`), le contexte de construction est une liste d'autorisation, le bytecode est précompilé. _Preuves : `Dockerfile:24-29,32-37`, `.dockerignore:3-7`, `pyproject.toml:6-14`_
- **Journaux proportionnés** : bibliothèques tierces au niveau WARNING (le bruit facturé à l'ingestion est évité), aucun contenu de question journalisé, journaux d'accès CloudFront et S3 désactivés par choix motivé, métriques métier tirées des journaux existants plutôt que d'appels supplémentaires. _Preuves : `src/rag_app/handler.py:30-33,151-155`, `infra/modules/rag-api/main.tf:116-121`, `infra/modules/frontend/main.tf:38,209`, `infra/modules/observability/main.tf:50-73`_
- **Diffusion statique efficace** : page en cache CloudFront 24 h et compressée, HTTP/2 et HTTP/3, pas de framework. _Preuves : `infra/modules/frontend/main.tf:17-19,149,175-183`_
- **CI économe sur plusieurs points** : annulation des exécutions de PR rendues obsolètes, cache partagé des fournisseurs Terraform, image reconstruite seulement si elle est absente d'ECR, commits de documentation seule ignorés par le déploiement, `timeout-minutes` sur tous les jobs. _Preuves : `.github/workflows/pull-request.yml:12,46-51`, `.github/workflows/deploy-dev.yml:12,33,69-72,97-100`_

## Faiblesses et constats

### [MEDIUM] SUS-F1 : Aucun cache des réponses, même pour les questions d'exemple proposées par la page
- **Preuves :** `web/index.html:31-34` (trois boutons de questions fixes), `web/app.js:108-113` (un clic envoie la question immédiatement), `src/rag_app/handler.py:135-140` (chaque requête relance l'agent complet), `src/rag_app/agent.py:126-132` ; coût mesuré d'environ 2000 tokens d'entrée et 82 de sortie par question : `docs/adr/0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md:16`. Aucune mention d'un cache de réponses dans les ADR ni dans la feuille de route (recherche sans résultat dans `docs/adr/` et `docs/roadmap-production.md`).
- **Impact :** l'inférence Bedrock sur GPU domine l'empreinte de la charge (ADR-0048 : le calcul Lambda pèse environ 1 % face à Bedrock). Pour une démo publique dont la page met en avant trois questions identiques pour tous les visiteurs, une part probablement importante du trafic recalcule exactement la même réponse : un embedding, au moins deux appels au LLM et une requête S3 Vectors à chaque fois. C'est l'anti-schéma décrit par AGENTCOST02 (« equivalent requests don't pay the full inference cost twice ») et par SUS 3 (optimiser ce qui consomme le plus). L'impact absolu reste faible au volume d'une démo.
- **Recommandation :** servir les questions d'exemple à partir de réponses pré-calculées (fichier JSON statique produit par la CI après l'évaluation, puis servi par CloudFront), puis mesurer le taux de questions répétées dans LangFuse avant d'aller plus loin.
- **Solution alternative :** cache applicatif à clé normalisée (question en minuscules, espaces réduits) dans DynamoDB à la demande avec TTL de 24 h, invalidé par le `image_tag` ou la version de l'index.
  - Avantages : couvre aussi les questions libres répétées ; serverless, coût quasi nul ; latence réduite (gain pour le pilier 04).
  - Inconvénients : un composant de plus et un droit IAM supplémentaire ; il faut versionner la clé avec le modèle, le prompt et l'index pour ne pas servir de réponse périmée ; la réponse n'est plus non déterministe, ce qui convient à une démo.
  - Effort : M (S pour la variante statique).
  - Impact sur les autres piliers : cost-optimization +, performance-efficiency +, reliability + (moins exposé à une indisponibilité de Bedrock pour les exemples), security neutre (une réponse publique sur un corpus public, sans donnée personnelle).

### [LOW] SUS-F2 : Mémoire Lambda surdimensionnée par rapport à l'usage mesuré (1024 Mo alloués, 209 Mo utilisés)
- **Preuves :** `infra/modules/rag-api/variables.tf:32-36`, `infra/envs/dev/app/variables.tf:41-45`, `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:17,35`
- **Impact :** environ 80 % de la mémoire réservée pendant chaque invocation reste inutilisée, alors que la durée est surtout de l'attente réseau (Bedrock, S3 Vectors). C'est l'anti-schéma de SUS05-BP01 (« resources with a low utilization level »). L'équipe l'a documenté et a reporté la réévaluation, ce qui atténue le constat. L'impact absolu est faible.
- **Recommandation :** exécuter AWS Lambda Power Tuning (512, 768 et 1024 Mo, en ARM64) sur le jeu d'évaluation, comme prévu à P7, et retenir la plus petite taille dont la latence p95 et le démarrage à froid restent acceptables. La valeur est déjà une variable.
- **Solution alternative :** aucune autre ; la mesure suffit.
- Renvois : cost-optimization, performance-efficiency (à noter dans un seul pilier, celui des coûts s'il le relève aussi).

### [LOW] SUS-F3 : Région choisie sans critère de durabilité
- **Preuves :** `docs/adr/0030-region-aws-paris-eu-west-3.md:9,13,15-20,24` (critères : public français, latence, disponibilité des modèles ; les options écartées ne mentionnent pas l'intensité carbone).
- **Impact :** SUS01-BP01 cite comme anti-schéma « You select the workload's Region based on your own location ». La contrainte de résidence des données dans l'UE est légitime, mais à l'intérieur de l'UE le critère carbone n'a pas été pesé. La région est paramétrable (`infra/envs/dev/*/variables.tf`, `default = "eu-west-3"`) et les profils d'inférence `eu.` répartissent déjà l'inférence sur plusieurs régions européennes ; l'écart réel est donc limité.
- **Recommandation :** ajouter à ADR-0030 une ligne « durabilité » qui compare les régions UE candidates (sources publiées d'AWS et de la méthode du *Customer Carbon Footprint Tool*). Il s'agit de documenter la décision, pas forcément de la changer.
- **Solution alternative :** aucune nécessaire ; une migration de région coûterait davantage que le gain attendu pour cette charge.

### [LOW] SUS-F4 : Travail de CI recalculé ou installé sans nécessité
- **Preuves :** `.github/workflows/deploy-dev.yml:128-129` (`uv sync --frozen` installe les groupes par défaut, `pyproject.toml:35` : `dev`, `local`, `lab`, donc Chroma et ses dépendances (onnxruntime, PyMuPDF…), alors que l'évaluation de la Lambda n'utilise que boto3 et langchain-core (`evaluate.py:117-143`, `call_api.py:19-21`)) ; `.github/workflows/deploy-dev.yml:9-13,113-133` (l'évaluation de 14 questions sur Bedrock tourne à chaque push non documentaire, même si ni l'image ni la configuration de la Lambda n'ont changé, par exemple pour un commit qui ne touche que `tests/` ou `.github/`) ; `.github/workflows/pull-request.yml:6-8,69-70` (plan des 5 couches à chaque PR, sans filtre de chemins).
- **Impact :** téléchargements et installations de plusieurs centaines de Mo et inférences d'évaluation répétées sans signal nouveau. Faible en absolu, mais récurrent (SUS 3 : retirer le travail sans valeur).
- **Recommandation :** `uv sync --frozen --no-default-groups` (ou `uv run --no-default-groups --with boto3`) dans le job d'évaluation ; conditionner `evaluate` à un changement effectif des couches `app`/`data`/`edge` (sortie `changed` de `scripts/apply-layer.sh`, déjà utilisée pour `edge`), tout en gardant `workflow_dispatch` pour une relance manuelle ; filtres `paths` par couche dans la matrice des plans.
- **Solution alternative :** aucune autre nécessaire.

### [INFO] SUS-F5 : La recherche exacte d'article calcule un embedding à chaque appel
- **Preuves :** `src/rag_app/store.py:115-123` (`similarity_search(f"ARTICLE {candidate}", …, filter=…)` : la requête est un filtre de métadonnées, mais S3 Vectors exige un vecteur, donc un appel d'embedding Bedrock par article demandé, jusqu'à deux par appel à cause de `candidate_numbers`).
- **Impact :** inférence d'embedding répétée pour un ensemble fini de chaînes (« ARTICLE 1 » à « ARTICLE 89 » environ). Négligeable face au LLM.
- **Recommandation :** mettre en cache le vecteur de `ARTICLE N` dans l'environnement d'exécution (dictionnaire ou `functools.lru_cache` autour de `embed_query`), puis appeler `similarity_search_by_vector`.

### [INFO] SUS-F6 : Dimension d'embedding maximale (1536) retenue sans comparaison avec les dimensions réduites
- **Preuves :** `infra/envs/dev/data/variables.tf:25-29`, `docs/adr/0037-embeddings-de-production-cohere-embed-v4-via-profil-eu.md:22,37` ; Cohere Embed v4 accepte des dimensions de 256 à 1536 (https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-embed-v4.html).
- **Impact :** stockage et calcul de similarité proportionnels à la dimension. Avec 146 chunks, l'effet est marginal (moins de 1 Mo) ; il deviendrait sensible si le corpus grossissait.
- **Recommandation :** lors d'une prochaine ré-indexation, mesurer Hit@4 et MRR en 512 et 1024 dimensions sur `retrieval_hard.json` et retenir la plus petite dimension qui ne dégrade pas la recherche.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| SUS-01 | Utilisation élevée ; retour à zéro, capacité alignée sur la demande (pas de consommation à vide) (×1,5) | Partial | `infra/modules/rag-api/main.tf:96-108` ; `infra/envs/dev/app/terraform.tfvars:4-6` ; `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:17,21,28,35` ; SUS02-BP01, SUS05-BP01. Retour à zéro et aucune capacité provisionnée, mais 80 % de la mémoire allouée reste inutilisée (SUS-F2). |
| SUS-02 | Calcul sobre en énergie (ARM/Graviton, serverless) (×1,5) | Met | `infra/modules/rag-api/variables.tf:21-30` ; `Dockerfile:2` ; `.github/workflows/deploy-dev.yml:31` ; `docs/adr/0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md:16-17,32` ; SUS05-BP02, GENSUS03 |
| SUS-03 | Services managés plutôt qu'une infrastructure autogérée toujours allumée (×1,0) | Met | Lambda, Bedrock, S3 Vectors, CloudFront, ECR, SSM : `infra/modules/rag-api/main.tf:96`, `infra/modules/vector-store/main.tf:4-26`, `infra/modules/frontend/main.tf:145`, `docs/adr/0023-amazon-s3-vectors-comme-base-vectorielle.md:20-21,26` ; aucune instance EC2, aucun conteneur ni cluster autogéré |
| SUS-04 | Minimisation des données : conservation et cycle de vie limités, pas de duplication inutile (×1,5) | Met | `infra/modules/rag-api/main.tf:9-14` ; `infra/modules/container-registry/main.tf:26-54` ; `infra/shared/main.tf:10-17` ; `infra/bootstrap/main.tf:57-73` ; `src/rag_app/store.py:79-82` ; `src/rag_app/ingest.py:50-60` ; `infra/envs/dev/data/main.tf:15` ; SUS 4 |
| SUS-05 | Algorithmes efficaces et traitements bornés (pas de recalcul ni de scrutation inutiles) (×1,0) | Partial | Bornes : `src/rag_app/config.py:31,48-50`, `src/rag_app/handler.py:26,34-53`, `src/rag_app/agent.py:126-132`. Lacunes : pas de cache des réponses répétées (SUS-F1), CI recalculée (SUS-F4), embedding répété (SUS-F5) ; SUS 3, AGENTCOST02 |
| SUS-06 | Traitement par lots ou asynchrone pour lisser l'utilisation, plutôt qu'une scrutation constante (×1,0) | Met | Aucune scrutation : `web/app.js:84,108-113` (un seul `fetch` à l'envoi) ; ingestion par lot ponctuelle `src/rag_app/ingest.py:53` ; CI à concurrence contrôlée `.github/workflows/pull-request.yml:10-12`, `.github/workflows/deploy-dev.yml:15-17`. Le chemin interactif est synchrone par nature (ADR-0039). |
| SUS-07 | Le choix de région tient compte de la durabilité quand c'est possible (×0,5) | Partial | `docs/adr/0030-region-aws-paris-eu-west-3.md:9,13,15-20` : région paramétrable et résidence UE justifiée, mais aucun critère carbone (SUS-F3) ; SUS01-BP01 |
| SUS-08 | Niveaux de stockage bien dimensionnés ; données froides sur des niveaux sobres (×1,0) | Met | S3 Vectors (stockage objet vectoriel) plutôt qu'un index en mémoire toujours allumé : `docs/adr/0023-amazon-s3-vectors-comme-base-vectorielle.md:20-21,26` ; métadonnées filtrables réduites au nécessaire : `infra/modules/vector-store/main.tf:21-25` ; volumes minimes (146 chunks, quelques fichiers statiques), sans donnée froide à hiérarchiser ; anciennes versions de l'état expirées : `infra/bootstrap/main.tf:57-73` |
| SUS-09 | Environnements de test et de dev non laissés allumés à vide (×1,0) | Met | Dev entièrement serverless, sans capacité provisionnée : `infra/modules/rag-api/main.tf:108`, `infra/envs/dev/app/terraform.tfvars:6` ; jobs de CI bornés (`timeout-minutes`) : `.github/workflows/deploy-dev.yml:33,86,118`, `.github/workflows/pull-request.yml:28,62` ; aucun exécuteur ni environnement éphémère persistant |
| SUS-10 | Volume et conservation de l'observabilité proportionnés (×0,5) | Met | `infra/modules/rag-api/variables.tf:66-70` (30 jours) ; `src/rag_app/handler.py:30-33` ; `infra/modules/rag-api/main.tf:116-121` ; `infra/modules/frontend/main.tf:209` (journaux d'accès désactivés) ; `_context/scans/checkov-skipped.txt:46,49` |

Calcul : Met = 1,5 + 1,0 + 1,5 + 1,0 + 1,0 + 1,0 + 0,5 = 7,5 ; Partial = (1,5 + 1,0 + 0,5) × 0,5 = 1,5 ; total 9,0 / 10,5 = **85,7, arrondi à 86** → maturité 4.

## Améliorations par ordre de priorité
| priorité | action | effort |
|----------|--------|--------|
| P1 | Servir les 3 questions d'exemple à partir de réponses pré-calculées par la CI, puis mesurer le taux de répétition dans LangFuse et décider d'un cache DynamoDB avec TTL (SUS-F1) | S |
| P2 | Dans `deploy-dev.yml`, installer seulement le nécessaire pour l'évaluation (`--no-default-groups`) et ne l'exécuter que si une couche a réellement changé ; filtres de chemins dans la matrice des plans de PR (SUS-F4) | S |
| P2 | Lambda Power Tuning en ARM64 (512, 768 et 1024 Mo) et adoption de la plus petite taille acceptable (SUS-F2) | S |
| P3 | Ajouter un critère de durabilité (intensité carbone des régions UE) à ADR-0030 (SUS-F3) | S |
| P3 | Mettre en cache le vecteur `ARTICLE N` dans l'environnement d'exécution (SUS-F5) | S |
| P3 | Mesurer la recherche en 512 et 1024 dimensions lors de la prochaine ré-indexation (SUS-F6) | M |

## Notes et hypothèses
- Mode statique uniquement (live_aws = OFF) : ni l'utilisation réelle (mémoire, invocations), ni la conservation effective des journaux, ni la présence de ressources orphelines hors Terraform n'ont été vérifiées dans le compte. Les mesures citées (209 Mo, tokens par question) viennent des ADR du projet, pas d'une observation directe.
- Documentation AWS consultée par le serveur MCP AWS (`search_documentation`) : URL citées dans « Charte et périmètre ».
- La conservation des traces LangFuse (service SaaS externe, `src/rag_app/config.py:53-55`) n'a pas pu être évaluée : elle sort du dépôt.
- Le forfait CloudFront impose `PriceClass_All` (`infra/envs/dev/edge/main.tf:36`) : cela réplique en cache la seule page statique sur davantage de points de présence. Effet négligeable, non retenu comme constat.
- `tracer.flush()` synchrone à chaque requête (`src/rag_app/handler.py:147-149`) prolonge un peu la durée facturée, mais c'est la pratique attendue sur Lambda (l'environnement est gelé après la réponse) ; non retenu.
- Bedrock est suspendu sur le compte depuis le 2026-10-19 (inventaire) : cela ne change rien à l'évaluation statique de la conception.
- Les constats SUS-F1 et SUS-F2 recoupent probablement le pilier 05 (coûts) et le pilier 04 (performance) : à dédupliquer par identifiant lors de la synthèse.
