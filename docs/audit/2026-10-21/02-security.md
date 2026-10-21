# Sécurité — Audit

**Score :** 75/100  **Maturité :** 4 (Managed)  **Couverture :** 85 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre
Ce pilier évalue la confidentialité, l'intégrité et la disponibilité : identités et accès (IAM, OIDC de la CI), protection des données au repos et en transit, exposition réseau, gestion des secrets, contrôles de détection, chaîne de livraison sécurisée (SDLC), et la sécurité applicative de la Lambda et de la page web.

Hors périmètre : sauvegarde et reprise (voir **Reliability, 03**) ; hygiène IaC (voir **Terraform, 08**). Les scripts du laboratoire (V1-V4, à la racine) sont exclus, sauf `evaluate.py` et `call_api.py` que la CI exécute.

Mode **statique** (live_aws = OFF) : aucune configuration de compte (racine/MFA, blocage d'accès public S3 au niveau du compte, protections de branche et d'environnement GitHub) n'a pu être vérifiée.

Ancrage documentaire (serveur MCP AWS) :
- SEC03-BP02 Grant least privilege access : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- SEC01-BP01 Separate workloads using accounts : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html
- SEC04-BP01 Configure service and application logging : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_detect_investigate_events_app_service_logging.html
- SEC06-BP06 Validate software integrity : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sec_protect_compute_validate_software_integrity.html
- Historique CloudTrail (événements de gestion uniquement, 90 jours) : https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html
- Politique TLS avec le certificat par défaut CloudFront (TLSv1) : https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html
- OAC et Function URL : https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html

## Points forts
- **CI sans clé stockée** : OIDC GitHub, audience vérifiée, sujet **immuable** construit avec les identifiants numériques du propriétaire et du dépôt (un dépôt renommé ou recréé ne correspond plus). _Preuve : `infra/modules/github-oidc/main.tf:13-17`, `infra/modules/github-oidc/main.tf:41-52`, `infra/shared/variables.tf:25-35`._
- **Deux rôles CI distincts**, avec un refus explicite de lecture des secrets LangFuse sur le rôle de plan (ReadOnlyAccess les lirait sinon) ; le préfixe des rôles CI (`github-rag-ci-`) diffère de celui du projet (`rag-`). _Preuve : `infra/modules/github-oidc/main.tf:57-86`, `infra/modules/github-oidc/variables.tf:19-29`._
- **Rôle d'exécution Lambda au plus juste** : protection contre le confused deputy (`aws:SourceAccount`), journaux limités à son groupe, Bedrock seulement via les profils `eu.` (condition `bedrock:InferenceProfileArn`, modèles `eu-*`), S3 Vectors limité à l'index, SSM limité aux deux paramètres. _Preuve : `infra/modules/rag-api/main.tf:18-34`, `infra/modules/rag-api/main.tf:42-87`, `infra/envs/dev/app/main.tf:50-52`, `infra/envs/dev/app/main.tf:66`._
- **Origines privées** : Function URL en `AWS_IAM`, appelable seulement par CETTE distribution (OAC SigV4, `source_arn`, `invoked_via_function_url = true`) ; bucket de la page privé (blocage d'accès public, ACL désactivées, OAC + `AWS:SourceArn`, refus du transport non chiffré). _Preuve : `infra/modules/rag-api/main.tf:134-138`, `infra/modules/frontend/main.tf:46-114`, `infra/modules/frontend/main.tf:128-142`, `infra/modules/frontend/main.tf:219-235`._
- **Bucket d'état** chiffré, versionné, privé, HTTPS obligatoire, `prevent_destroy`. _Preuve : `infra/bootstrap/main.tf:20-101`._
- **Registre ECR** : étiquettes immuables, analyse à l'envoi, chiffrement KMS, politique limitant le téléchargement au service Lambda pour les fonctions `rag-*`, image déployée par empreinte. _Preuve : `infra/modules/container-registry/main.tf:4-22`, `infra/modules/container-registry/main.tf:59-81`, `infra/envs/dev/app/main.tf:46`._
- **WAF à 4 règles** (réputation IP, limite par IP, CommonRuleSet, KnownBadInputs) en mode blocage. _Preuve : `infra/modules/web-acl/main.tf:16-108`._
- **Défense en profondeur contre l'emballement des coûts** : concurrence réservée 1, plafond de tokens, coupe-circuit budgétaire automatique (Deny Bedrock). _Preuve : `infra/envs/dev/app/terraform.tfvars:6`, `infra/envs/dev/app/main.tf:77-79`, `infra/modules/budget-guard/main.tf:16-34`, `infra/modules/budget-guard/main.tf:118-143`._
- **Validation des entrées** : corps ≤ 4 Kio, JSON typé, question ≤ 500 caractères, `recursion_limit` du graphe, filtres S3 Vectors structurés (`$eq`, aucune concaténation), outils de l'agent en lecture seule. _Preuve : `src/rag_app/handler.py:26`, `src/rag_app/handler.py:107-120`, `src/rag_app/agent.py:47-54`, `src/rag_app/agent.py:131`, `src/rag_app/store.py:74-76`._
- **Front sans XSS** : la réponse du modèle n'est jamais injectée comme HTML (nœuds texte uniquement), CSP stricte (`default-src 'none'`), en-têtes de sécurité gérés par CloudFront. _Preuve : `web/app.js:25-38`, `web/index.html:8-9`, `infra/modules/frontend/main.tf:25-27`._
- **Confidentialité** : journaux sans contenu des questions (longueur et noms d'outils seulement), bibliothèques tierces au niveau WARNING, LangFuse masque toute entrée, sortie et métadonnée. _Preuve : `src/rag_app/handler.py:30-33`, `src/rag_app/handler.py:151-155`, `src/rag_app/tracing.py:21-23`, `src/rag_app/tracing.py:66-67`._
- **Secrets hors du dépôt et de l'état** : SecureString créés hors Terraform, sans argument de ligne de commande ; `.env` ignoré ; contexte Docker en liste blanche ; gitleaks et detect-private-key en pre-commit. _Preuve : `infra/envs/dev/app/main.tf:36-43`, `scripts/put_langfuse_keys.py:1-4`, `scripts/put_langfuse_keys.py:34`, `.gitignore:16`, `.dockerignore`, `.pre-commit-config.yaml:15-21`._
- **Chaîne d'approvisionnement figée** : actions par SHA, images de base par empreinte, `uv.lock --frozen`, Dependabot sur 5 écosystèmes, pip-audit `--strict` sur les dépendances de production (0 vulnérabilité), checkov 251/0. _Preuve : `.github/workflows/pull-request.yml:30-38`, `Dockerfile:13`, `Dockerfile:16`, `Dockerfile:32`, `.github/dependabot.yml`, `.pre-commit-config.yaml:55-63`, `_context/scans/pip-audit-prod.txt`, `_context/scans/checkov-summary.txt`._
- **Application vérifiable** : plan enregistré puis application de CE plan seulement. _Preuve : `scripts/apply-layer.sh:20`, `scripts/apply-layer.sh:37`._

## Faiblesses / constats

### [HIGH] SEC-F1 — Le rôle de déploiement CI peut s'octroyer des droits équivalents administrateur
- **Preuve :** `infra/modules/github-oidc/main.tf:122-125` (PowerUserAccess) ; `infra/modules/github-oidc/main.tf:128-138` (`iam:CreateRole`, `iam:UpdateAssumeRolePolicy`, `iam:PutRolePolicy`, `iam:PassRole` sur `role/rag-*`, sans condition `iam:PermissionsBoundary`) ; `infra/modules/github-oidc/main.tf:141-151` (attache/détache de toute politique `rag-*`) ; `infra/modules/budget-guard/main.tf:30-31` + `infra/envs/dev/observability/main.tf:43` (la politique du coupe-circuit s'appelle `rag-dev-deny-bedrock`, donc détachable) ; risque reconnu dans `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:35`. Critère : SEC03-BP02 (permissions boundaries), https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- **Impact :** quiconque exécute du code sous ce rôle (fusion dans `develop`, compte GitHub compromis, action ou dépendance piégée) peut créer un rôle `rag-x` avec une politique en ligne `*:*` et une confiance vers un compte externe (porte dérobée persistante), puis s'en servir pour modifier les rôles de la CI eux-mêmes. Il peut aussi neutraliser le coupe-circuit budgétaire (détacher la politique de refus, `budgets:*` via PowerUserAccess). Le risque résiduel de l'ADR-0056 est donc plus large que la seule « politique en ligne ». Ce qui l'atténue : dépôt privé, développeur seul, environnement GitHub `dev`, actions figées par SHA.
- **Recommandation :** (1) Créer une politique limite `rag-boundary`, et n'autoriser `CreateRole`, `PutRolePolicy`, `AttachRolePolicy` et `UpdateAssumeRolePolicy` qu'avec la condition `iam:PermissionsBoundary = rag-boundary` ; interdire `DeleteRolePermissionsBoundary` et `PutRolePermissionsBoundary` vers une autre limite. (2) Refuser explicitement `iam:DetachRolePolicy` sur `policy/rag-*-deny-bedrock`, et refuser `budgets:Modify*`, `budgets:Delete*` et `budgets:ExecuteBudgetAction`. (3) Remplacer à terme PowerUserAccess par une politique par service (lambda, ecr, s3 état, ssm `/rag/*`, cloudfront, wafv2, s3vectors, logs, sns).
- **Solution alternative :** retirer l'IAM de la CI. Les rôles `rag-*` (exécution Lambda, budgets) passent dans une couche « identité » appliquée à la main par l'administrateur, comme `shared`, et la CI ne gère plus que le calcul et le contenu. Avantages : aucune voie d'élévation, modèle simple. Inconvénients : une modification d'IAM redevient manuelle et la CI ne couvre plus toute l'infrastructure. Effort M. Impact sur les autres piliers : operational-excellence − (une étape manuelle), terraform ± (une couche de plus).

### [MEDIUM] SEC-F2 — Le job d'évaluation tourne avec le rôle de déploiement et installe tout l'arbre de dépendances du laboratoire
- **Preuve :** `.github/workflows/deploy-dev.yml:124-129` (rôle `github-rag-ci-deploy`, puis `uv sync --frozen`) ; `pyproject.toml:35` (`default-groups = ["dev", "local", "lab"]`) ; `_context/scans/pip-audit-all.txt` (chromadb 1.5.9 : 5 avis, groupe `local`).
- **Impact :** un paquet compromis ou vulnérable du laboratoire (chromadb, pymupdf4llm, langchain-ollama…), qu'aucune passe de pip-audit ne bloque, s'exécute avec PowerUserAccess et les droits IAM du constat SEC-F1. L'évaluation n'a pourtant besoin que de `lambda:InvokeFunctionUrl` et de la lecture d'un paramètre SSM.
- **Recommandation :** créer un rôle `github-rag-ci-eval` (confiance sur l'environnement `dev`), limité à `lambda:InvokeFunctionUrl` sur `rag-dev-api` et à `ssm:GetParameter` sur `/rag/dev/api/function-url` ; installer seulement le nécessaire (`uv sync --frozen --no-default-groups`, plus boto3).
- **Solution alternative :** appeler l'API publique par CloudFront, sans identifiants AWS (le garde-fou mesure alors aussi le chemin réel, WAF compris). Avantages : aucun droit AWS dans ce job. Inconvénients : les requêtes de la CI consomment la limite WAF par IP et peuvent être bloquées. Effort S. Impact : reliability +.

### [MEDIUM] SEC-F3 — Aucun contrôle de détection (pas de trail CloudTrail, ni GuardDuty, Security Hub, Config, IAM Access Analyzer)
- **Preuve :** aucune ressource `aws_cloudtrail`, `aws_guardduty_*`, `aws_securityhub_*`, `aws_config_*` ni `aws_accessanalyzer_*` dans `infra/**/*.tf` (recherche dans tout `infra/`) ; l'exception `infra/bootstrap/main.tf:15` justifie l'absence de journaux d'accès S3 par « CloudTrail trace déjà les appels d'API », alors que l'historique par défaut ne contient que les événements de **gestion** des 90 derniers jours, sans les lectures d'objets de l'état (https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html). Critère : SEC04-BP01 (risque High si absent).
- **Impact :** une élévation de privilèges (SEC-F1), une porte dérobée IAM ou une fuite de l'état ne déclenche aucune alerte, et l'enquête est limitée à 90 jours d'événements de gestion.
- **Recommandation :** créer un trail multi-régions vers un bucket dédié : la première copie des événements de gestion est gratuite, seul le stockage S3 coûte, quelques centimes. Activer GuardDuty (coût faible sur un petit compte, essai de 30 jours) avec une règle EventBridge vers le sujet SNS existant, et un analyseur d'accès externe IAM Access Analyzer (gratuit). En option, les événements de données sur le bucket d'état.
- **Solution alternative :** au minimum, IAM Access Analyzer et une alarme CloudWatch sur `CreateRole`/`PutRolePolicy` via un trail vers CloudWatch Logs. Avantages : coût quasi nul. Inconvénients : couverture partielle. Effort S. Impact : cost − (quelques €/mois au plus), operational-excellence +.

### [MEDIUM] SEC-F4 — Dev et prod prévus dans un même compte, avec un seul rôle de déploiement pour tous les environnements
- **Preuve :** `infra/modules/github-oidc/main.tf:30` (une seule confiance « deploy » pour la liste `deploy_environments`) ; `infra/modules/github-oidc/main.tf:114-119` ; `infra/modules/github-oidc/main.tf:137` (`rag-*` couvre `rag-dev-*` et `rag-prod-*`) ; `docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`. Critère : SEC01-BP01 (https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html) et SEC03-BP02 (« isolate development and production through separate AWS accounts »).
- **Impact :** ajouter `prod` à `deploy_environments` donnerait à un job dev les mêmes droits sur la prod. Une compromission de dev devient une compromission de prod, et le rayon d'impact du constat SEC-F1 s'étend au compte entier.
- **Recommandation :** pour la prod, un compte dédié (Organizations ; l'ADR-0028 rend le compte paramétrable). À défaut, un rôle de déploiement **par environnement**, aux ressources préfixées `rag-<env>-*`, et un environnement GitHub `prod` avec relecteurs obligatoires.
- **Solution alternative :** compte unique, mais rôles par environnement et limites de permissions distinctes. Avantages : pas d'Organizations à mettre en place. Inconvénients : pas de vraie frontière, car les quotas et les services globaux restent partagés. Effort M. Impact : cost ± (pas de coût direct), operational-excellence −.

### [MEDIUM] SEC-F5 — Un seul visiteur peut saturer l'API (déni de service de la démo)
- **Preuve :** `infra/envs/dev/app/terraform.tfvars:6` (concurrence réservée 1) ; `infra/envs/dev/edge/variables.tf:19-23` (30 requêtes par IP sur 5 minutes) ; `infra/modules/web-acl/main.tf:49-55` ; `infra/modules/frontend/main.tf:170` (délai de 30 s).
- **Impact :** sous la limite WAF, une seule IP (environ 27 questions en 5 minutes) peut occuper l'unique exécution la majeure partie du temps, et deux IP la saturent : les autres visiteurs reçoivent des refus (throttling). Le coût reste maîtrisé ; c'est la disponibilité qui cède. L'API est anonyme par conception (démo publique), d'où le verdict Partial sur SEC-08.
- **Recommandation :** en prod, une concurrence réservée à 3-5 associée au plafond budgétaire ; une limite de débit plus basse pour `/api/*` dès qu'un palier WAF le permet ; un message d'attente côté page sur les réponses 429.
- **Solution alternative :** jeton anti-robot (AWS WAF CAPTCHA/Challenge) sur `/api/ask`. Avantages : bloque l'automatisation simple. Inconvénients : indisponible dans le forfait gratuit (ADR-0051), coût par défi. Effort M. Impact : reliability +, cost −. _Renvoi : reliability (03), performance-efficiency (04)._

### [LOW] SEC-F6 — TLS côté visiteurs : politique TLSv1 imposée par le certificat par défaut
- **Preuve :** `infra/modules/frontend/main.tf:205-207`, `infra/modules/frontend/main.tf:214` (exception CKV_AWS_174) ; https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html (« CloudFront automatically sets the security policy to TLSv1 »).
- **Impact :** CloudFront accepte TLS 1.0 et 1.1 pour les clients anciens ; les navigateurs modernes négocient TLS 1.2 ou 1.3. Risque faible, accepté par l'ADR-0032 (pas de domaine).
- **Recommandation :** avec un domaine propre (prod), un certificat ACM et `minimum_protocol_version = "TLSv1.2_2021"` (ou `TLSv1.3_2025`).
- **Solution alternative :** aucune sans domaine propre ; l'approche actuelle est acceptable pour une démo.

### [LOW] SEC-F7 — Rôle de plan : ReadOnlyAccess appliqué au code non fusionné des PR
- **Preuve :** `infra/modules/github-oidc/main.tf:64-67` ; `.github/workflows/pull-request.yml:63-82` (init et plan du code de la PR avec ce rôle).
- **Impact :** une PR (collaborateur, ou Dependabot si OIDC lui était accordé) peut lire tout ce que couvre ReadOnlyAccess : objets S3 (état, page), journaux CloudWatch, configuration des fonctions. Seuls les secrets LangFuse sont exclus. Atténuation : dépôt privé, développeur seul, PR des forks sans jeton OIDC.
- **Recommandation :** ajouter des refus ciblés (`logs:GetLogEvents`, `logs:StartQuery`, `s3:GetObject` hors du bucket d'état), ou partir de ViewOnlyAccess complété des lectures dont Terraform a besoin.

### [LOW] SEC-F8 — Intégrité de la chaîne de livraison incomplète
- **Preuve :** `.github/workflows/deploy-dev.yml:78` (`--provenance=false --sbom=false`) ; `.github/workflows/pull-request.yml:43-44` (terraform-docs téléchargé sans vérification d'empreinte) ; protections de branche (`develop`) et d'environnement (`dev`) configurées dans GitHub, absentes du dépôt, donc non vérifiables (`docs/adr/0058-ci-deploiement-en-dev-gitops-garde-fou-qualite.md:15`). Critère : SEC06-BP06.
- **Impact :** aucune attestation de provenance ne relie l'image ECR au commit ; un binaire falsifié servi par GitHub Releases s'exécuterait dans le job de contrôles (sans identifiants AWS).
- **Recommandation :** vérifier la somme SHA-256 de terraform-docs ; générer une attestation (`actions/attest-build-provenance`) ou au moins un SBOM ; documenter ou codifier (ruleset) les protections de `develop` et de l'environnement `dev`.

### [LOW] SEC-F9 — Résultats de l'analyse ECR non exploités
- **Preuve :** `infra/modules/container-registry/main.tf:13-15` (`scan_on_push` basique) ; `.pre-commit-config.yaml:53-54` (l'analyse ECR ne couvre que les paquets du système) ; aucune étape de `.github/workflows/deploy-dev.yml` ni aucune alarme ne lit les résultats.
- **Impact :** une CVE critique de l'image de base serait détectée mais ignorée jusqu'à la prochaine PR Dependabot.
- **Recommandation :** règle EventBridge « ECR Image Scan » (sévérité CRITICAL/HIGH) vers le sujet SNS existant, ou étape `aws ecr describe-image-scan-findings` bloquante avant `apply`.

### [LOW] SEC-F10 — Secrets sous la clé gérée `aws/ssm` : l'accès ne tient qu'à des politiques IAM
- **Preuve :** `infra/modules/rag-api/main.tf:77-78` ; `infra/modules/github-oidc/main.tf:69-79` (le refus explicite est la seule barrière pour le rôle de plan) ; PowerUserAccess (`infra/modules/github-oidc/main.tf:122-125`) autorise le rôle de déploiement à déchiffrer ces SecureString.
- **Impact :** toute identité du compte autorisée à `ssm:GetParameter` peut lire les clés LangFuse ; aucune politique de clé n'apporte de seconde barrière. Les clés LangFuse sont de longue durée, sans rotation documentée.
- **Recommandation :** en prod, une clé KMS dédiée (environ 1 $/mois) dont la politique réserve `kms:Decrypt` au rôle de la Lambda et à l'administrateur ; une procédure de rotation des clés LangFuse.

### [INFO] SEC-F11 — Incohérence documentaire sur la visibilité du dépôt
- **Preuve :** `infra/envs/dev/observability/main.tf:14` (« dépôt public ») contre `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:9` (« privé »).
- **Impact :** plusieurs atténuations reposent sur un dépôt privé : plans publiés en commentaire de PR (`.github/workflows/pull-request.yml:94-118`), runner ARM, revue. Le statut réel doit être confirmé.
- **Recommandation :** corriger le commentaire ; si le dépôt devient public, revoir la publication des plans en commentaire.

## Grille de critères
| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SEC-01 | IAM au moindre privilège | Partial | `infra/modules/rag-api/main.tf:42-87` (exemplaire) ; `infra/modules/github-oidc/main.tf:122-151` (déployeur à voie d'élévation) ; `infra/modules/github-oidc/main.tf:64-67` |
| SEC-02 | Pas d'identifiants de longue durée ; SSM, rôles | Met | `infra/modules/github-oidc/main.tf:20-52` ; `infra/envs/dev/app/main.tf:36-43` ; `scripts/put_langfuse_keys.py:34` ; `.gitignore:16` ; `.pre-commit-config.yaml:18-21` |
| SEC-03 | Chiffrement au repos | Met | `infra/bootstrap/main.tf:32-40` ; `infra/modules/frontend/main.tf:61-69` ; `infra/modules/vector-store/main.tf:8-11` ; `infra/modules/container-registry/main.tf:19-21` (SNS non chiffré : messages sans donnée, `infra/modules/observability/main.tf:13-17`) |
| SEC-04 | TLS imposé, pas de point d'accès en clair | Partial | `infra/modules/frontend/main.tf:168-169`, `:177`, `:190`, `:90-106` ; `infra/bootstrap/main.tf:76-94` ; politique TLSv1 imposée par le certificat par défaut `infra/modules/frontend/main.tf:205-207` (SEC-F6) |
| SEC-05 | Segmentation et exposition minimale du réseau | Met | Aucune ressource VPC ni port ouvert ; Lambda hors VPC justifié (`infra/modules/rag-api/main.tf:124`) ; seuls points d'entrée : CloudFront et la Function URL signée (`infra/modules/rag-api/main.tf:134-138`) |
| SEC-06 | Pas d'exposition publique des données et des surfaces d'administration | Met | `infra/modules/frontend/main.tf:46-59`, `:72-88` ; `infra/bootstrap/main.tf:42-55` ; `infra/modules/container-registry/main.tf:59-81` (blocage public S3 au niveau du compte non vérifiable en statique) |
| SEC-07 | Clés KMS gérées par le client et rotation, si pertinent | Partial | Absence justifiée pour un corpus public et un état sans secret (`_context/scans/checkov-skipped.txt`, CKV_AWS_145/158) ; clés gérées par AWS (`infra/modules/container-registry/main.tf:17-21`, `infra/modules/rag-api/main.tf:77-78`) ; pas de clé dédiée aux secrets (SEC-F10) |
| SEC-08 | Authentification et autorisation des points d'accès exposés | Partial | Origine : `infra/modules/rag-api/main.tf:136`, `infra/modules/frontend/main.tf:219-235` ; façade `/api/*` anonyme par conception, compensée par `infra/modules/web-acl/main.tf:41-62` et `infra/envs/dev/app/terraform.tfvars:6`, mais saturable (SEC-F5) |
| SEC-09 | Validation des entrées, protection contre les injections | Met | `src/rag_app/handler.py:107-120` ; `src/rag_app/agent.py:47-54` ; `src/rag_app/store.py:74-76` ; `web/app.js:25-38` ; `web/index.html:8-9` ; `infra/modules/web-acl/main.tf:65-108` |
| SEC-10 | Contrôles de détection (CloudTrail, Config, GuardDuty, Security Hub) | Missing | Absents de `infra/` ; `infra/bootstrap/main.tf:15` s'appuie sur un trail inexistant (SEC-F3) |
| SEC-11 | Gestion des vulnérabilités des dépendances et de l'image | Partial | `uv.lock`, `Dockerfile:13`, `Dockerfile:16`, `Dockerfile:32`, `.github/dependabot.yml`, `.pre-commit-config.yaml:55-63`, `infra/modules/container-registry/main.tf:13-15` ; résultats ECR non exploités (SEC-F9), vulnérabilités du laboratoire installées en CI (SEC-F2) |
| SEC-12 | Secrets jamais journalisés ; données personnelles | Met | `src/rag_app/handler.py:30-33`, `:151-155` ; `src/rag_app/tracing.py:21-23`, `:66-70` ; `infra/envs/dev/observability/main.tf:29` |
| SEC-13 | Authenticité des webhooks et rappels | N/A | Aucun webhook ni rappel entrant dans le périmètre (seule entrée : `/api/ask`, `/api/health`, `src/rag_app/handler.py:128-133`) |
| SEC-14 | Sécurité de la CI/CD | Partial | `.github/workflows/pull-request.yml:14-15`, `:63-66` (permissions minimales) ; actions par SHA ; `scripts/apply-layer.sh:20-37` ; manques : `.github/workflows/deploy-dev.yml:78`, `:124-129`, `.github/workflows/pull-request.yml:43-44` (SEC-F2, SEC-F8) |
| SEC-15 | Rayon d'impact contenu (rôles par service, frontières de compte et de réseau) | Partial | Rôles distincts : `infra/modules/rag-api/main.tf:36-40`, `infra/modules/budget-guard/main.tf:54-78`, `infra/modules/github-oidc/main.tf:57-119` ; compte unique et déployeur commun (SEC-F4) |

Calcul : crédits 14,25 / poids applicables 19,0 → **75/100** (SEC-13 N/A exclu).

## Améliorations prioritaires
| priorité | action | effort |
|----------|--------|--------|
| P1 | Limite de permissions imposée par condition `iam:PermissionsBoundary` sur la création et la modification des rôles `rag-*` ; refus de détacher `rag-*-deny-bedrock` et de modifier les budgets (SEC-F1) | M |
| P1 | Rôle CI dédié à l'évaluation (InvokeFunctionUrl seulement) et installation minimale des dépendances (SEC-F2) | S |
| P1 | Trail CloudTrail multi-régions, GuardDuty avec alerte SNS, IAM Access Analyzer (SEC-F3) | S |
| P2 | Prod dans un compte séparé, ou au minimum un rôle de déploiement par environnement avec relecteurs sur `prod` (SEC-F4) | M |
| P2 | Concurrence et limite de débit adaptées en prod ; gestion des réponses 429 dans la page (SEC-F5) | S |
| P3 | Alerte EventBridge sur les résultats d'analyse ECR CRITICAL/HIGH (SEC-F9) | S |
| P3 | Empreinte de terraform-docs, attestation de provenance de l'image, protections GitHub documentées ou codifiées (SEC-F8) | S |
| P3 | Clé KMS dédiée aux SecureString en prod ; rotation des clés LangFuse (SEC-F10) | S |
| P3 | Domaine propre et TLSv1.2_2021 minimum en prod (SEC-F6) ; restreindre ReadOnlyAccess du rôle de plan (SEC-F7) | M |

## Notes et hypothèses
- Mode statique : la configuration du compte (MFA racine, blocage d'accès public S3 au niveau du compte, Bedrock suspendu), l'état réel déployé et les réglages GitHub (protection de `develop`, règles de l'environnement `dev`, visibilité du dépôt) n'ont pas été vérifiés.
- Le fichier `.env` n'a pas été lu (référencé par son nom seulement) ; `.env.example` ne contient que des valeurs fictives.
- Scans réutilisés : checkov (251/0/49 exceptions motivées, relues ; CKV2_AWS_47 est bien un faux positif, la règle KnownBadInputs étant présente dans `infra/modules/web-acl/main.tf:88-108`), pip-audit, tflint, actionlint. trivy et tfsec absents.
- Les exceptions documentées (SSE-S3, absence de journaux d'accès CloudFront et WAF pour minimiser la collecte d'IP, certificat par défaut) sont jugées raisonnables dans le contexte (démo, < 30 €/mois). Seules celles qui ont un effet sécurité réel sont reprises en constats, avec une sévérité atténuée.
- Injection de prompt : l'impact est borné (outils en lecture seule sur un corpus public, rendu en texte, CSP stricte) ; l'absence de Bedrock Guardrails n'est pas retenue comme constat.
- Ancrage AWS : serveur MCP de documentation disponible et utilisé (URL citées ci-dessus).
