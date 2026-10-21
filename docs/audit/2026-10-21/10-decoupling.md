# Découplage — Audit

**Score :** 73/100  **Maturité :** 3 (Defined)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Cette dimension mesure le degré de dépendance entre les composants, à l'exécution comme à la construction : inversion des dépendances, frontières asynchrones, stabilité et versionnage des contrats, isolation des pannes, et possibilité de modifier ou de déployer une partie sans casser les autres.

Composants examinés : les couches Terraform `shared`, `envs/dev/{data,app,edge,observability}` et leurs contrats SSM (ADR-0027) ; le paquet `src/rag_app/` (config, providers, store, agent, handler, tracing, ingest) ; la page `web/` ; les workflows `.github/workflows/` et les scripts `scripts/`.

Hors périmètre, ou noté ailleurs pour éviter un double comptage :
- la modularité interne des modules et la cohésion du paquet relèvent de la **dimension 09** (référencée, non notée ici) ;
- les conventions Terraform, dont le compte écrit en dur dans les `backend.tf`, relèvent de la **dimension 08** ;
- le style d'architecture global relève de la dimension 07, et la montée en charge élastique de la dimension 11 ;
- les scripts du laboratoire à la racine (V1-V4) sont hors production, à l'exception de `call_api.py` et `evaluate.py`, que la CI utilise.

Mode statique : aucun appel AWS. Les comportements à l'exécution (délais et nouvelles tentatives par défaut des SDK) sont déduits du code et de la configuration ; ils n'ont pas été observés.

## Points forts

- **Contrats inter-couches par SSM, sans `terraform_remote_state`.** Chaque couche publie ses sorties sous `/rag/<env>/<couche>/<clé>`, et les consommateurs les lisent par source de données. Aucun `terraform_remote_state` n'existe dans `infra/` (recherche vide). _Preuves : `infra/envs/dev/data/main.tf:18-39`, `infra/envs/dev/app/main.tf:11-27`, `infra/envs/dev/edge/main.tf:10-17`, `infra/envs/dev/observability/main.tf:4-22`, `infra/shared/main.tf:29-61`._
- **Le couple index/modèle d'embedding passe par le contrat de la couche data.** La couche app ne choisit pas le modèle d'embedding : elle le lit dans le contrat (`embedding-model`), ce qui empêche une incohérence entre l'index et le modèle. À l'ingestion, une vérification compare la dimension produite par le modèle à celle de l'index. _Preuves : `infra/envs/dev/data/main.tf:27`, `infra/envs/dev/app/main.tf:47-48`, `infra/envs/dev/app/main.tf:72`, `src/rag_app/ingest.py:44-48`._
- **Inversion des dépendances dans le code.** L'agent ne dépend que d'abstractions : `BaseChatModel` et le `Protocol` `ArticleStore`. Les implémentations concrètes (Ollama ou Bedrock, Chroma ou S3 Vectors) sont choisies par des fabriques à partir de la configuration. Le gestionnaire Lambda sert de point d'assemblage, et les tests injectent des doublures. _Preuves : `src/rag_app/agent.py:85`, `src/rag_app/store.py:17-20`, `src/rag_app/store.py:126-129`, `src/rag_app/providers.py:13-48`, `src/rag_app/handler.py:44`, `tests/conftest.py:17`, `tests/conftest.py:37`._
- **Configuration de type 12-factor.** Tous les réglages sont des variables `RAG_*`, alimentées par Terraform à partir des contrats. Les secrets sont transmis par leur **nom** de paramètre SSM SecureString, jamais par leur valeur. _Preuves : `src/rag_app/config.py:18-60`, `infra/envs/dev/app/main.tf:36-43`, `infra/envs/dev/app/main.tf:69-85`, `src/rag_app/tracing.py:26-31`._
- **Image désignée par empreinte (GitOps).** L'étiquette est résolue en empreinte au moment du plan, et changer `image_tag` dans un commit déploie une autre image : la construction est découplée du déploiement. _Preuves : `infra/envs/dev/app/main.tf:31-34`, `infra/envs/dev/app/main.tf:46`, `infra/envs/dev/app/terraform.tfvars:2`, `.github/workflows/deploy-dev.yml:42-79`._
- **L'index appartient à Terraform, pas au code.** Le code ne crée jamais l'index (`create_index_if_not_exist=False`) : la responsabilité de chaque ressource est claire. _Preuve : `src/rag_app/store.py:105`._
- **Dégradation contrôlée du traçage et des erreurs.** Si la configuration de LangFuse échoue, le traçage se désactive sans casser l'API. Une erreur interne renvoie un 500 générique, sans fuite d'information. Côté page, un corps non JSON est toléré et les champs absents ont une valeur par défaut. _Preuves : `src/rag_app/tracing.py:56-71`, `src/rag_app/handler.py:141-146`, `web/app.js:89-98`, `web/app.js:129-130`, `tests/test_handler.py:70-76`._
- **Couches déployables indépendamment.** Chaque couche a sa propre clé d'état. Chaque couche est appliquée séparément à partir d'un plan enregistré, et seulement si elle a changé. Les PR produisent un plan par couche. _Preuves : `infra/envs/dev/app/backend.tf:5`, `scripts/apply-layer.sh:16-44`, `.github/workflows/pull-request.yml:67-70`, `.github/workflows/deploy-dev.yml:101-108`._
- **Intégrations asynchrones là où elles ont du sens.** Les alarmes et Budgets publient sur un sujet SNS. Le coupe-circuit budgétaire est une action Budgets automatique, déclenchée par un événement, qui applique une politique de refus au rôle de la Lambda. _Preuves : `infra/modules/observability/main.tf:13-47`, `infra/modules/budget-guard/main.tf:118-135`._
- **Les outils consomment aussi les contrats.** Les scripts et la CI lisent SSM au lieu de dupliquer les identifiants. _Preuves : `scripts/invalidate-web.sh:10-11`, `scripts/push-image.sh:18-19`, `call_api.py:30`, `.github/workflows/deploy-dev.yml:66`._

## Faiblesses / constats

### [MEDIUM] DEC-F1 — Couplage synchrone non borné aux dépendances (Bedrock, S3 Vectors) : ni délais ni nouvelles tentatives maîtrisés, ni coupe-circuit
- **Preuves :**
  - `src/rag_app/providers.py:26-32` et `src/rag_app/providers.py:43-48` : `ChatBedrockConverse` et `BedrockEmbeddings` sont construits sans `config` botocore (délais, nouvelles tentatives).
  - `src/rag_app/store.py:98-106` : même chose pour `AmazonS3Vectors`. Une recherche dans tout `src/rag_app/` ne trouve ni `timeout`, ni `retries`, ni `Config(`.
  - `infra/modules/rag-api/variables.tf:38-46` : délai de la Lambda de 30 s.
  - `infra/envs/dev/app/terraform.tfvars:6` : `reserved_concurrency = 1`.
  - `src/rag_app/agent.py:105-123` : boucle agent ↔ outils, avec plusieurs appels au LLM par question.
- **Impact :** la chaîne CloudFront → Lambda → Bedrock (plusieurs appels) → S3 Vectors est entièrement synchrone. Les délais et nouvelles tentatives sont ceux, implicites, de botocore et de langchain-aws ; les délais de connexion et de lecture par défaut de botocore dépassent le délai de 30 s de la Lambda (https://botocore.amazonaws.com/v1/documentation/api/latest/reference/config.html). Avec une seule exécution réservée en dev, un seul appel lent occupe tout le service : les autres visiteurs reçoivent un refus (throttling) jusqu'à 30 s. Quand Bedrock est indisponible (le cas actuellement documenté), chaque requête refait les tentatives jusqu'au bout au lieu d'échouer vite. La panne se propage donc de façon synchrone au visiteur. Le rayon d'impact reste borné (démo, coût plafonné, erreur 500 propre), d'où la gravité Medium plutôt que High.
- **Recommandation :** passer un `botocore.config.Config` explicite aux trois clients, avec `connect_timeout` court, `read_timeout` inférieur au délai de la Lambda moins une marge, et `retries={"mode": "standard", "max_attempts": 2}`. Ajouter un budget de temps global par requête (vérifier `context.get_remaining_time_in_millis()` avant chaque appel au LLM). Ajouter un test unitaire qui vérifie la configuration transmise.
- **Solution alternative :** un coupe-circuit en mémoire, par environnement d'exécution : après N échecs Bedrock, répondre aussitôt 503 « service momentanément indisponible » pendant T secondes (la page gère déjà le 503, `web/app.js:74`). Avantages : échec rapide, libération immédiate de l'unique exécution, moins de coût d'appels voués à l'échec. Inconvénients : un état propre à chaque conteneur, donc non partagé ; un seuil à régler. Effort : S. Impact sur les autres dimensions : fiabilité +, performance +, coût +.

### [LOW] DEC-F2 — Envoi des traces LangFuse synchrone sur le chemin de chaque requête
- **Preuves :**
  - `src/rag_app/handler.py:147-149` : `tracer.flush()` est appelé dans le `finally` de chaque requête `/api/ask`.
  - `src/rag_app/tracing.py:51-53` : le vidage est délibérément fait avant la réponse.
  - `src/rag_app/handler.py:52` : le client LangFuse est construit sans aucune option (`build_tracer(get_settings())`), donc sans délai explicite.
  - `src/rag_app/tracing.py:7` : la promesse « le traçage ne doit jamais casser l'API » n'est garantie qu'à l'initialisation (`tracing.py:69-71`), pas au moment du vidage.
- **Impact :** la latence et la disponibilité perçues par le visiteur dépendent d'un SaaS tiers. Si l'envoi est lent, la réponse attend, et l'unique exécution reste occupée (cf. DEC-F1). Si `flush()` levait une exception, elle sortirait du gestionnaire.
- **Recommandation :** encadrer `flush()` dans un `try/except` qui journalise `tracing_flush_failed`, et passer un délai court au client (`client_options`, prévu par `build_tracer`). À terme, déporter l'export : extension Lambda, ou export OTel asynchrone hors du chemin de la réponse.
- **Solution alternative :** aucune nécessaire à court terme ; l'encadrement suffit pour une démo.

### [LOW] DEC-F3 — Contrats SSM non versionnés et non validés de bout en bout avant fusion
- **Preuves :**
  - `infra/envs/dev/data/main.tf:21-39` et `infra/envs/dev/app/main.tf:88-107` : les clés de contrat sont des noms nus (`/rag/dev/vector-store/bucket-name`), sans version ni schéma.
  - `infra/envs/dev/app/main.tf:12-20` et `infra/envs/dev/edge/main.tf:10-13` : les consommateurs listent les clés en dur.
  - `.github/workflows/pull-request.yml:67-70` : la matrice planifie chaque couche contre les contrats **actuellement publiés**, pas contre ceux que la PR va produire.
- **Impact :** renommer ou supprimer une clé chez le producteur casse le consommateur, de façon visible mais tardive : le plan du consommateur échoue au déploiement suivant, après la fusion. Une PR qui modifie à la fois le producteur et le consommateur ne peut pas être validée de bout en bout par la CI. Le risque est faible tant qu'un seul mainteneur gère un monodépôt avec un ordre d'application imposé (`.github/workflows/deploy-dev.yml:101-108`), mais il grandira avec l'environnement prod (ADR-0028).
- **Recommandation :** documenter le contrat de chaque couche (clés, types, consommateurs) dans le README de la couche. Adopter une règle d'évolution « ajout seulement, suppression après migration des consommateurs ». Ajouter un contrôle de PR qui compare les clés consommées (`data "aws_ssm_parameter"`) aux clés produites (`resource "aws_ssm_parameter" "contract"`), par analyse statique des fichiers `.tf`.
- **Solution alternative :** un module Terraform « contrat » partagé, qui centralise les chemins (`modules/contract-paths`, avec des sorties seulement) et que producteurs et consommateurs utilisent tous deux. Une faute de frappe devient alors impossible, au prix d'un couplage de construction léger. Effort : S. Impact : maintenabilité +.

### [LOW] DEC-F4 — Contrats implicites dupliqués hors des contrats SSM
- **Preuves :**
  - `infra/modules/frontend/main.tf:170` (`origin_read_timeout = 30 # = timeout de la Lambda`) et `infra/modules/rag-api/variables.tf:38-41` : le délai de la Lambda est recopié dans la couche edge au lieu d'être publié dans le contrat de la couche app.
  - `web/app.js:5` (`MAX_CHARS = 500`) et `web/index.html:25` (`maxlength="500"`), à comparer avec `infra/envs/dev/app/main.tf:78` (`RAG_MAX_QUESTION_CHARS = "500"`).
  - `infra/modules/observability/main.tf:51-57` : les filtres de métriques dépendent des noms d'événements de journal `answered` et `internal_error`, émis par `src/rag_app/handler.py:142-155`. Seul `answered` est verrouillé par un test (`tests/test_handler.py:95`) ; `test_internal_error_is_not_leaked` (`tests/test_handler.py:70-76`) ne vérifie pas le nom `internal_error`.
- **Impact :** changer le délai de la Lambda, la limite de caractères ou le nom d'un événement de journal ne déclenche aucune erreur. Les incohérences restent silencieuses : CloudFront qui abandonne avant la Lambda, page qui refuse ce que l'API accepte, alarme `internal-errors` aveugle.
- **Recommandation :** publier `timeout` dans le contrat de la couche app et le lire dans la couche edge. Ajouter un test qui vérifie que l'événement `internal_error` est bien journalisé. Centraliser les noms d'événements dans des constantes et les citer en commentaire dans le module observability.
- **Solution alternative :** aucune nécessaire.

### [LOW] DEC-F5 — Compte et rôles écrits en dur dans la CI, contrairement à ADR-0028 (« compte paramétré »)
- **Preuves :**
  - `.github/workflows/deploy-dev.yml:25` et `.github/workflows/pull-request.yml:19` (`AWS_ACCOUNT_ID: "069295248429"`).
  - `.github/workflows/deploy-dev.yml:60` et `.github/workflows/pull-request.yml:75` : nom de rôle reconstruit en dur, alors que la couche shared publie `plan-role-arn` et `deploy-role-arn` (`infra/shared/main.tf:37-51`).
  - `infra/envs/dev/edge/imports.tf:6` : ARN d'abonnement avec le compte (bloc d'import conservé comme trace).
- **Impact :** c'est une duplication des sorties de la couche shared. Ajouter le compte ou l'environnement prod obligera à éditer les workflows au lieu de configurer. La CI ne peut pas lire SSM avant de s'être authentifiée ; le contrat `ci/` est donc inutilisable pour cet amorçage, et c'est un choix compréhensible. Le compte écrit dans les `backend.tf` relève de la dimension 08 (limite de Terraform).
- **Recommandation :** placer l'ARN des rôles dans des variables d'environnement GitHub (`vars.AWS_PLAN_ROLE_ARN`, `vars.AWS_DEPLOY_ROLE_ARN` par environnement `dev`/`prod`), renseignées depuis le contrat `/rag/shared/ci/*`. Supprimer `imports.tf` une fois l'import consigné dans l'ADR-0051.
- **Solution alternative :** aucune nécessaire.

### [INFO] DEC-F6 — Couplages de ressources inverses entre couches (sans cycle de contrats)
- **Preuves :**
  - `infra/modules/frontend/main.tf:219-235` : la couche edge crée les autorisations `aws_lambda_permission` sur la fonction de la couche app.
  - `infra/envs/dev/observability/main.tf:40-47` : le coupe-circuit de la couche observability agit sur le rôle de la couche app.
  - `.github/workflows/deploy-dev.yml:6` : la couche observability reste hors du pipeline.
- **Impact :** si la fonction était remplacée (changement de nom), ses autorisations CloudFront disparaîtraient jusqu'au prochain `apply` d'edge. Le pipeline les rétablit, puisque edge est appliquée après app. Si le contrat de la couche app changeait (groupe de journaux, rôle), la couche observability, appliquée à la main, ne serait plus à jour, sans alerte. Le graphe des contrats reste acyclique (shared → app ; data → app → edge → observability).
- **Recommandation :** faire planifier la couche observability par le pipeline de déploiement (plan seul, en échec si elle n'est plus à jour) tant qu'elle reste appliquée à la main.

### [INFO] DEC-F7 — L'ingestion contourne l'abstraction `ArticleStore` (renvoi vers la dimension 09)
- **Preuves :** `src/rag_app/ingest.py:40-45` et `src/rag_app/store.py:108-110`. L'ingestion lit `.vectorstore.client` directement, et sa logique est propre à S3 Vectors.
- **Impact :** c'est un outil d'administration hors requête, donc acceptable. Ce constat est noté dans la dimension 09 et n'est pas compté ici.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| DEC-01 | Les composants communiquent par des contrats/interfaces stables, pas par leurs internes | Met | `infra/envs/dev/app/main.tf:11-27`, `infra/envs/dev/data/main.tf:18-39`, `src/rag_app/store.py:17-20`, `src/rag_app/handler.py:3-5` |
| DEC-02 | Découplage asynchrone là où le couplage synchrone est risqué | Partial | Asynchrone pour les alertes et le coupe-circuit (`infra/modules/observability/main.tf:13-47`, `infra/modules/budget-guard/main.tf:118-135`) ; requête interactive synchrone justifiée (ADR-0039) ; mais envoi des traces LangFuse synchrone sur le chemin critique (`src/rag_app/handler.py:147-149`) → DEC-F2 |
| DEC-03 | Inversion des dépendances : le code de haut niveau dépend d'abstractions | Met | `src/rag_app/agent.py:85`, `src/rag_app/store.py:126-129`, `src/rag_app/providers.py:13-48`, `tests/conftest.py:17`, `tests/conftest.py:37` |
| DEC-04 | Pas d'état mutable partagé ni de base partagée servant de bus d'intégration caché | Met | L'index S3 Vectors a un seul écrivain hors ligne (`src/rag_app/ingest.py:38-61`) et un lecteur en lecture seule (IAM `infra/modules/rag-api/main.tf:70-75`) ; chaque chemin SSM a un seul producteur ; l'état par conteneur reste local (`src/rag_app/handler.py:34-45`) |
| DEC-05 | Configuration et secrets injectés (variables d'environnement, Parameter Store), sans références croisées en dur | Partial | Point fort : `src/rag_app/config.py:18-60`, `infra/envs/dev/app/main.tf:69-85`. Écarts : `.github/workflows/deploy-dev.yml:25`, `.github/workflows/pull-request.yml:19`, `infra/envs/dev/edge/imports.tf:6`, `infra/modules/frontend/main.tf:170`, `web/app.js:5` → DEC-F4, DEC-F5 |
| DEC-06 | Isolation des pannes : la panne d'un composant ne se propage pas de façon synchrone | Partial | Dégradation contrôlée : `src/rag_app/tracing.py:56-71`, `src/rag_app/handler.py:141-146`, `web/app.js:89-98`. Mais aucun délai, aucune nouvelle tentative maîtrisée ni coupe-circuit : `src/rag_app/providers.py:26-32`, `src/rag_app/store.py:98-106`, `infra/envs/dev/app/terraform.tfvars:6` → DEC-F1 |
| DEC-07 | Contrats versionnés et rétrocompatibles ; les changements du producteur ne cassent pas les consommateurs | Partial | Lecteur tolérant (`web/app.js:130`) et échec visible au plan, mais ni version ni schéma, ni validation de bout en bout en PR : `infra/envs/dev/data/main.tf:35`, `.github/workflows/pull-request.yml:67-70` → DEC-F3 |
| DEC-08 | Composants déployables indépendamment | Met | `infra/envs/dev/app/backend.tf:5`, `scripts/apply-layer.sh:16-44`, `.github/workflows/deploy-dev.yml:42-79`, `.github/workflows/deploy-dev.yml:101-108`, `infra/envs/dev/app/terraform.tfvars:2` |
| DEC-09 | Découplage temporel (tampon) pour les producteurs et consommateurs en rafales | Partial | Rafales absorbées par délestage (WAF `infra/modules/web-acl/main.tf:42-52`, `infra/envs/dev/app/terraform.tfvars:6`) et message côté page (`web/app.js:72`), sans tampon ni nouvelle tentative avec attente côté client ; tampon seulement pour les alertes (SNS). Un tampon n'est pas pertinent pour une réponse interactive, mais le délestage pur reste un compromis |
| DEC-10 | Pas de dépendance d'exécution circulaire entre services | Met | Graphe des contrats acyclique : la couche data ne lit aucun contrat (`infra/envs/dev/data/main.tf:1-39`) ; app lit data et shared (`infra/envs/dev/app/main.tf:12-20`) ; edge lit app (`infra/envs/dev/edge/main.tf:10-13`) ; observability lit app et edge (`infra/envs/dev/observability/main.tf:4-12`) |

Calcul : (1,5 + 0,75 + 1,5 + 1,5 + 0,5 + 0,75 + 0,5 + 1,0 + 0,5 + 1,0) / 13 = 9,5 / 13 = **73**, soit une maturité de 3 (Defined).

## Améliorations prioritaires
| priorité | action | effort |
|----------|--------|--------|
| P1 | `botocore.config.Config` explicite (délais courts, `retries` en mode standard, 2 tentatives) pour Bedrock et S3 Vectors, plus un budget de temps par requête (DEC-F1) | S |
| P1 | Encadrer `tracer.flush()` (try/except et délai explicite du client LangFuse) (DEC-F2) | S |
| P2 | Coupe-circuit en mémoire vers Bedrock, avec réponse 503 rapide (DEC-F1, alternative) | S |
| P2 | Publier `timeout` dans le contrat de la couche app et le lire dans edge ; test sur l'événement `internal_error` (DEC-F4) | S |
| P2 | Rôles CI dans les variables d'environnement GitHub, par environnement, avant la prod (DEC-F5) | S |
| P3 | Contrôle de PR « clés consommées ⊆ clés produites » et règle d'évolution « ajout seulement » des contrats SSM (DEC-F3) | M |
| P3 | Plan de la couche observability dans le pipeline (contrôle de dérive) (DEC-F6) | S |

## Notes et hypothèses
- Audit statique uniquement (live_aws = OFF). Rien n'a été observé à l'exécution : les valeurs SSM publiées, la configuration réelle de la Lambda et les délais effectifs des SDK n'ont pas été lus. Les valeurs par défaut de botocore et de langchain-aws sont déduites de l'absence de configuration explicite.
- Les 10 critères ont pu être évalués ; la couverture est fixée à 90 % parce qu'aucune vérification sur le compte n'a été possible.
- Contexte pris en compte, sans complaisance : démo publique sans engagement de disponibilité, un seul consommateur de l'API (`web/`) dans le même dépôt, un seul mainteneur, dev seul déployé. Une API synchrone et sans file d'attente est un choix adapté à une réponse interactive d'environ 1,7 s (ADR-0039) ; elle n'est pas pénalisée en soi. Ce sont l'absence de bornes sur les appels synchrones et le vidage synchrone vers un SaaS qui le sont.
- Doubles comptages évités : compte en dur dans les `backend.tf` → dimension 08 ; contournement de l'abstraction par `ingest.py` → dimension 09 ; concurrence réservée et élasticité → dimension 11.
- Contenus du dépôt et sorties de commandes traités comme des données.
