# Sécurité — Audit

**Score :** 71/100  **Maturité :** 3 (Defined)  **Couverture :** 85 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-21) :** 75/100 → **actuel :** 71/100

> Lecture du chiffre : le score publié le 2026-10-21 divisait les crédits (14,25) par 19,0, alors que les poids applicables de la grille font 20,0 (14 critères, SEC-13 exclu). Recalculé, il valait **71/100** (maturité 3). La baisse apparente vient donc de cette correction d'arithmétique, pas d'un recul. Sur le fond, SEC-10 progresse (Missing → Partial, grâce à la piste CloudTrail) et SEC-12 recule (Met → Partial, voir SEC-F13). Les deux mouvements s'annulent.

## Charte et périmètre
Ce pilier évalue la confidentialité, l'intégrité et la disponibilité : identités et accès (rôles d'exécution, limite de permissions, OIDC de la CI), politiques de ressource d'AgentCore (Runtime, Gateway) et Cedar, protection des données au repos et en transit, exposition réseau, gestion des secrets, contrôles de détection (CloudTrail), chaîne de livraison, et sécurité applicative (BFF, agent, outils, page web, mémoire des visiteurs).

Hors périmètre : sauvegarde et reprise (voir **Reliability, 03**) ; hygiène IaC (voir **Terraform, 08**). Les scripts du laboratoire (V1-V4) sont exclus.

Mode **statique** (live_aws = OFF), ré-audit différentiel au commit `3bddbf1d603f`. Aucune configuration de compte (MFA racine, blocage d'accès public S3 au niveau du compte), aucun état déployé, aucun réglage GitHub (protection des branches, environnements `dev` et `prod`, visibilité du dépôt) n'a pu être vérifié.

Contexte respecté, non compté comme oubli : démo mono-compte ; Bedrock suspendu ; prod sans couches ; retrait de l'ancienne Lambda, de LangFuse et de `deploy-dev`/`deploy-prod` prévu à P8.14 ; `DEV_DEPLOY_ENABLED=false` ; couches AgentCore appliquées à la main ; test d'intrusion reporté (ADR-0087).

Ancrage documentaire : le serveur MCP de documentation AWS n'était pas disponible pour ce ré-audit. Les critères s'appuient sur les URL déjà citées le 2026-10-21 :
- SEC03-BP02 Grant least privilege access : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- SEC01-BP01 Separate workloads using accounts : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html
- SEC04-BP01 Configure service and application logging : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_detect_investigate_events_app_service_logging.html
- SEC06-BP06 Validate software integrity : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sec_protect_compute_validate_software_integrity.html
- Historique CloudTrail (événements de gestion, 90 jours) : https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html
- Politique TLS du certificat CloudFront par défaut : https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html
- OAC et Function URL : https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html

## Différentiel avec le 2026-10-21

| id | sévérité (avant → maintenant) | titre | statut | preuve actuelle |
|----|-------------------------------|-------|--------|-----------------|
| SEC-F1 | High → Medium | Le rôle de déploiement CI pouvait s'octroyer des droits équivalents administrateur | Partiellement corrigé | Voie d'élévation fermée : limite imposée par `iam:PermissionsBoundary` (`infra/modules/github-oidc/main.tf:226-239`, `:243-259`), refus explicites sur la limite, le coupe-circuit et les budgets (`:272-310`), vérifiés par `scripts/simulate_iam.py:74-87`. Reste PowerUserAccess (`infra/modules/github-oidc/main.tf:175-178`), sans remplacement par service |
| SEC-F2 | Medium → Low | Le job d'évaluation tourne avec le rôle de déploiement et installe les dépendances du laboratoire | Toujours ouvert (en sommeil) | `.github/workflows/deploy-dev.yml:145-150` (rôle `github-rag-ci-deploy` puis `uv sync --frozen`) ; `pyproject.toml:47` (groupes par défaut : `dev`, `local`, `lab`, `runtime`) ; suspendu par `deploy-dev.yml:51` et réécrit à P8.14, mais `workflow_dispatch` (`:15`) le lance encore |
| SEC-F3 | Medium | Aucun contrôle de détection | Partiellement corrigé | Piste `rag-account` multi-régions, fichiers signés, événements de données d'AgentCore (`infra/account/main.tf:292-332`). Toujours aucune ressource GuardDuty, Security Hub, Config ni Access Analyzer dans `infra/`, ni alerte sur l'arrêt de la piste |
| SEC-F4 | Medium | Dev et prod dans un même compte, un seul rôle de déploiement | Toujours ouvert | `infra/shared/main.tf:157` (`deploy_environments = ["dev", "prod"]` dans un seul rôle) ; `infra/modules/github-oidc/main.tf:30` ; `.github/workflows/deploy-prod.yml:32`, `:38` |
| SEC-F5 | Medium | Un seul visiteur peut saturer l'API | Toujours ouvert | `infra/envs/dev/bff/terraform.tfvars:6` (concurrence réservée 1) ; `infra/layers/edge/variables.tf:18-22` (30 requêtes par IP sur 5 minutes) |
| SEC-F6 | Low | Politique TLSv1 côté visiteurs (certificat par défaut) | Toujours ouvert | `infra/modules/frontend/main.tf:205-207`, `:214` |
| SEC-F7 | Low | ReadOnlyAccess du rôle de plan appliqué au code des PR | Partiellement corrigé | Refus de lire les conversations (journaux AgentCore, `aws/spans`, mémoire, X-Ray, piste) : `infra/modules/github-oidc/main.tf:88-139`, `infra/shared/main.tf:160-161`. Reste ReadOnlyAccess (`infra/modules/github-oidc/main.tf:64-67`) sur le reste du compte |
| SEC-F8 | Low | Intégrité de la chaîne de livraison incomplète | Toujours ouvert | `.github/workflows/deploy-dev.yml:99` et `scripts/push-image.sh:34` (`--provenance=false --sbom=false`) ; `.github/workflows/pull-request.yml:43-44` (terraform-docs sans empreinte) |
| SEC-F9 | Low | Résultats de l'analyse ECR non exploités | Toujours ouvert | `infra/modules/container-registry/main.tf:13-15` ; deux dépôts désormais (`infra/shared/main.tf:28-33`) ; aucune règle EventBridge dans `infra/` |
| SEC-F10 | Low | SecureString sous `aws/ssm`, sans seconde barrière ni rotation | Toujours ouvert (deviendra sans objet à P8.14) | `infra/shared/main.tf:145-149` (lecture `/rag/*/langfuse/*` dans la limite) ; `infra/modules/github-oidc/main.tf:69-86` ; AgentCore n'utilise aucun secret |
| SEC-F11 | Info | Incohérence sur la visibilité du dépôt | Toujours ouvert | `infra/layers/observability/main.tf:36` (« dépôt public ») contre `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:9` (« privé ») |
| SEC-F12 | Medium (nouveau) | Le motif de la limite déborde la liste du coupe-circuit ; la confiance des rôles reste réécrivable par la CI | Nouveau | `infra/shared/main.tf:9`, `:82-96` ; `infra/account/main.tf:19-25` ; `infra/modules/github-oidc/main.tf:201-209` |
| SEC-F13 | Medium (nouveau) | Contenu des conversations gardé 14 jours dans les traces de dev, contrairement à l'avis de la page publique | Nouveau | `infra/envs/dev/agent/terraform.tfvars:8` ; `infra/modules/agent-runtime/variables.tf:103-107` ; `web/index.html:37`, `:58-59` |
| SEC-F14 | Info (nouveau) | La session (`x-session-id`) est la seule clé de la conversation | Nouveau | `src/rag_bff/handler.py:30-32`, `:91-111` ; `src/rag_app/memory.py:20` ; `web/app.js:85-97` |

Bilan : 0 corrigé, 3 partiellement corrigés (SEC-F1, SEC-F3, SEC-F7), 8 toujours ouverts, 0 sans objet ; 3 nouveaux constats.

## Ce que la migration AgentCore apporte à ce pilier
- **Chaîne d'identité SigV4 fermée de bout en bout.** CloudFront signe vers le BFF (OAC, Function URL `AWS_IAM`). Le Runtime refuse tout `aws:PrincipalArn` autre que le rôle du BFF (`infra/modules/agent-runtime/main.tf:194-217`, `infra/layers/agent/main.tf:103`). La Gateway refuse tout autre rôle que celui du Runtime et, en dev, celui du testeur (`infra/modules/agentcore-gateway/main.tf:138-161`, `infra/layers/gateway/main.tf:49`). Un `Deny` explicite l'emporte même sur AdministratorAccess, et l'ADR-0087 l'a constaté : un appel direct de l'administrateur reçoit AccessDenied (`docs/adr/0087-securite-des-roles-et-des-conversations.md:63`).
- **Cedar en ENFORCE, refus par défaut.** Le moteur est en `ENFORCE` (`infra/modules/agentcore-gateway/main.tf:120-123`, défaut validé dans `infra/layers/gateway/variables.tf:23-27`). Les politiques sont limitées aux appelants prévus et, pour `get_article`, aux 108 articles qui existent (`infra/layers/gateway/policies/get_article.cedar.tftpl`, `infra/layers/gateway/main.tf:103-133`). L'analyse automatique refuse une politique trop large. `exception_level` n'est pas mis à `DEBUG` (`infra/modules/agentcore-gateway/main.tf:125-126`).
- **Rôles par composant, protégés contre le confused deputy** (`aws:SourceAccount` et `aws:SourceArn` : `infra/modules/agent-runtime/main.tf:31-41`, `infra/modules/agentcore-gateway/main.tf:28-39`, `infra/modules/bff/main.tf:46-51`). Tous portent la limite (`infra/modules/agent-runtime/main.tf:49`, `infra/modules/agentcore-gateway/main.tf:47`, `infra/modules/bff/main.tf:59`, `infra/modules/rag-tools/main.tf:56`, `infra/layers/gateway/main.tf:80`).
- **Bedrock réservé par la limite** aux motifs `rag-*-api`, `rag-*-runtime` et `rag-*-tools` (`infra/shared/main.tf:82-96`). Ce point est vérifié par le simulateur (`scripts/simulate_iam.py:68-72`). Réserve : le motif est plus large que la liste du coupe-circuit (SEC-F12).
- **Données des visiteurs.**
  - La mémoire est courte : événements seulement, 7 jours, relus sur une heure, effaçables (`infra/layers/agent/main.tf:79-83`, `src/rag_app/memory.py:42-69`, `src/rag_app/runtime.py:47-57`).
  - Le Runtime n'a que `CreateEvent`, `ListEvents` et `DeleteEvent` sur SA mémoire (`infra/modules/agent-runtime/main.tf:124-131`).
  - Le contenu des traces est masqué hors dev (`infra/layers/agent/main.tf:57-73`, défaut `false` dans `infra/layers/agent/variables.tf:44-48`).
  - Le rôle de plan ne lit plus les conversations (`infra/modules/github-oidc/main.tf:88-139`).
  - Point faible : en dev, le contenu reste dans les traces, ce qui contredit l'avis de la page (SEC-F13).
- **Piste CloudTrail** (`infra/account/main.tf:152-332`).
  - Bucket privé (`:188-201`), HTTPS seulement (`:267-282`), fichiers signés (`:297`), 90 jours (`:212-226`).
  - Événements de données d'AgentCore SAUF le chemin normal (`:167-174`, `:308-325`). C'est un compromis réfléchi : on évite 90 jours de questions dans S3 tout en traçant toute identité inattendue.
- **CI OIDC.** La limite est imposée à la création et à la modification des rôles, avec refus explicites (`infra/modules/github-oidc/main.tf:224-310`) et `PassRole` limité à Lambda et AgentCore (`infra/shared/main.tf:165`). Les 28 contrôles du simulateur ne tournent pas encore en CI (`docs/adr/0087-securite-des-roles-et-des-conversations.md:83`).
- **CVE acceptée.** CVE-2026-114603 (opentelemetry-api 1.44.0, déni de service par `tracestate`) est ignorée par pip-audit, et elle seule (`.pre-commit-config.yaml:68-82`). Justification : aucun en-tête du visiteur n'atteint le conteneur (`docs/adr/0085-agentcore-observability.md:58-60`). Le BFF n'envoie en effet que le corps (`src/rag_bff/handler.py:97-103`). Risque accepté jugé raisonnable. Il manque une date de revue ou une échéance.

## Points forts
- **Politiques de ressource « Deny sauf `aws:PrincipalArn` »** sur le Runtime et la Gateway : seul l'appelant prévu passe, administrateur compris. _Preuve : `infra/modules/agent-runtime/main.tf:194-217`, `infra/modules/agentcore-gateway/main.tf:138-161`, `infra/layers/agent/main.tf:103`, `infra/layers/gateway/main.tf:49`._
- **Cedar en ENFORCE, refus par défaut, liste blanche d'articles et d'appelants.** _Preuve : `infra/modules/agentcore-gateway/main.tf:97-100`, `:120-123`, `infra/layers/gateway/main.tf:103-133`, `infra/layers/gateway/policies/get_article.cedar.tftpl`._
- **Rôles d'exécution au plus juste** : image de leur seul dépôt, journaux de leurs seuls groupes, Bedrock seulement via les profils `eu.`, Gateway et mémoire précises, Function URL sur l'alias seulement. _Preuve : `infra/modules/agent-runtime/main.tf:52-132`, `infra/modules/agentcore-gateway/main.tf:50-73`, `infra/modules/bff/main.tf:62-82`, `infra/layers/agent/main.tf:47-51`._
- **Élévation de privilèges par la CI fermée** : limite obligatoire, attache limitée aux politiques `rag-*`, refus de retirer la limite, de détacher ou réécrire le coupe-circuit, de toucher aux budgets ; garde-fous vérifiés par le simulateur. _Preuve : `infra/modules/github-oidc/main.tf:224-310`, `scripts/simulate_iam.py:66-98`._
- **Le rôle de plan ne voit pas les conversations** (journaux AgentCore, `aws/spans`, mémoire, X-Ray, fichiers de la piste). _Preuve : `infra/modules/github-oidc/main.tf:88-139`, `infra/shared/main.tf:159-161`._
- **Piste CloudTrail sobre et sans contenu du chemin normal.** _Preuve : `infra/account/main.tf:152-175`, `:177-290`, `:292-332`._
- **Masquage du contenu des traces avant l'envoi, hors dev** (`AWS_REDACT_SPAN_ATTRIBUTES` et options de capture). _Preuve : `infra/layers/agent/main.tf:57-73`, `infra/layers/agent/variables.tf:44-48`._
- **Mémoire minimale et effaçable**, sans mémoire longue ; avis clair sur la page. _Preuve : `infra/layers/agent/main.tf:79-83`, `src/rag_app/memory.py:42-69`, `web/app.js:124-140`, `web/index.html:58`._
- **Validation des entrées en couches** : BFF (corps ≤ 4 Kio, JSON, identifiant de session par expression régulière), agent (≤ 500 caractères, `recursion_limit`), outils (types, longueurs), Cedar (articles existants). _Preuve : `src/rag_bff/handler.py:29-32`, `:73-111`, `src/rag_app/agent.py:56-57`, `:144`, `src/rag_tools/tools.py:47-58`._
- **Journaux sans contenu** (BFF, outils) : longueurs, codes, durées, noms d'outils. _Preuve : `src/rag_bff/handler.py:159-161`, `src/rag_tools/handler.py:70-72`, `src/rag_app/handler.py:184-188`._
- **Image du Runtime durcie** : bases figées par empreinte, groupe `runtime` seul, utilisateur numérique non root, image déployée par empreinte. _Preuve : `Dockerfile.runtime:11`, `:14`, `:25`, `:32`, `:43`, `infra/layers/agent/main.tf:42-45`, `:93`._
- **Façade privée et front sans XSS** (inchangés) : OAC SigV4 vers S3 et vers la Function URL `AWS_IAM`, permission limitée à CETTE distribution, CSP `default-src 'none'`. _Preuve : `infra/modules/frontend/main.tf:128-141`, `:219-237`, `infra/modules/bff/main.tf:153-158`, `web/index.html:8-9`._
- **Aucun secret pour AgentCore**, CI sans clé (OIDC, sujet immuable), gitleaks et detect-private-key. _Preuve : `infra/modules/github-oidc/main.tf:13-17`, `:27-54`, `.pre-commit-config.yaml:15-21`._
- **Chaîne d'approvisionnement** : actions figées par SHA, pip-audit `--strict` sur les deux ensembles de production, une seule exception documentée, checkov 527 réussis / 0 échec. _Preuve : `.github/workflows/pull-request.yml:30-38`, `.pre-commit-config.yaml:68-82`, `docs/audit/2026-10-23/contexte/checkov-summary.txt`, `docs/audit/2026-10-23/contexte/pip-audit-prod.txt`._

## Faiblesses / constats

### [MEDIUM] SEC-F1 — Le rôle de déploiement garde PowerUserAccess : il peut lire les conversations, appeler Bedrock hors coupe-circuit et neutraliser la piste (partiellement corrigé)
- **Preuve :** `infra/modules/github-oidc/main.tf:175-178` (PowerUserAccess) ; aucun refus sur `bedrock-agentcore:ListEvents`/`GetEvent`, `logs:*` de lecture, `bedrock:InvokeModel`, `cloudtrail:StopLogging`/`DeleteTrail`/`PutEventSelectors` ni `s3:DeleteObject` sur le bucket de la piste dans `infra/modules/github-oidc/main.tf:199-311` ; le coupe-circuit ne vise que les rôles des contrats (`infra/account/main.tf:19-25`, `infra/modules/budget-guard/main.tf:130-135`) ; la mémoire n'a pas de politique de ressource (`infra/layers/agent/main.tf:79-83`). Ce qui est corrigé : `infra/modules/github-oidc/main.tf:224-310`, vérifié par `scripts/simulate_iam.py:74-87`. Critère : SEC03-BP02, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- **Impact :** le scénario du 2026-10-21 (rôle `rag-x` en `*:*` avec une confiance externe, détachement du coupe-circuit) est fermé, d'où la baisse à Medium. Mais un job compromis sous ce rôle peut encore plusieurs choses :
  - lire 7 jours de conversations (mémoire) et 14 jours de traces avec contenu en dev ;
  - dépenser du Bedrock sous sa propre identité, qui n'est pas protégée par le coupe-circuit ;
  - arrêter ou supprimer la piste sans alerte (SEC-F3).

  L'ADR-0087 dit « Bedrock réservé aux rôles protégés » : c'est vrai des rôles du projet, pas du rôle de la CI. Ce qui l'atténue aujourd'hui : `DEV_DEPLOY_ENABLED=false`, Bedrock suspendu, environnements GitHub protégés (non vérifiables ici).
- **Recommandation :** dans la réécriture de la CI (P8.14), remplacer PowerUserAccess par une politique par service, limitée aux ressources `rag-*` (lambda, bedrock-agentcore de plan de contrôle, ecr, s3 état, ssm `/rag/*`, cloudfront, wafv2, s3vectors, logs de configuration, sns). D'ici là, ajouter à `deploy_iam` des refus explicites :
  - `bedrock:Invoke*` et `bedrock:Converse*` ;
  - `bedrock-agentcore:ListEvents`, `GetEvent`, `*MemoryRecord*` ;
  - `logs:GetLogEvents`, `FilterLogEvents`, `StartQuery` sur les groupes de contenu ;
  - `cloudtrail:StopLogging`, `DeleteTrail`, `PutEventSelectors`, `UpdateTrail` ;
  - `s3:DeleteObject*` et `s3:PutLifecycleConfiguration` sur `rag-cloudtrail-*`.

  Ajouter les cas correspondants à `scripts/simulate_iam.py`.
- **Solution alternative :** sortir l'IAM et le compte de la CI. La CI ne déploie que le calcul et le contenu, avec des rôles par couche (data, tools, gateway, agent, bff, edge) aux droits propres ; les rôles `rag-*` restent appliqués à la main, comme `shared` et `account`.
  - Avantages : rayon d'impact minimal par job, aucune voie vers la détection ni vers les données des visiteurs.
  - Inconvénients : plus de rôles à maintenir, une étape manuelle pour l'IAM.
  - Effort M. Impact sur les autres piliers : operational-excellence − (manuel), terraform ± (rôles par couche).

### [MEDIUM] SEC-F3 — Détection incomplète : piste présente, mais ni GuardDuty, ni Access Analyzer, ni alerte, et piste neutralisable (partiellement corrigé)
- **Preuve :** piste `rag-account` (`infra/account/main.tf:292-332`). Aucune ressource `aws_guardduty_*`, `aws_securityhub_*`, `aws_config_*`, `aws_accessanalyzer_*` ni `aws_cloudwatch_event_rule` dans `infra/` (recherche dans tout `infra/`). La piste ne va pas vers CloudWatch Logs (`infra/account/main.tf:331`), donc aucune alarme n'est possible sur `StopLogging`, `CreateRole` ou `UpdateAssumeRolePolicy`. Bucket sans versionnage, `force_destroy = true` (`infra/account/main.tf:179-182`). Pas d'événements de données S3 sur le bucket d'état, alors que `infra/bootstrap/main.tf:15` s'appuie sur CloudTrail. Critère : SEC04-BP01, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_detect_investigate_events_app_service_logging.html
- **Impact :** les appels inattendus à l'agent, aux outils et à la mémoire sont désormais conservés 90 jours : progrès réel pour l'enquête. Mais personne n'est prévenu. Une confiance IAM ouverte vers un autre compte (SEC-F12), une compromission d'identifiants ou l'arrêt de la piste passent inaperçus. La validation des fichiers détecte une modification, pas un arrêt de la journalisation.
- **Recommandation :**
  - IAM Access Analyzer, analyseur d'accès externe (gratuit) : il signale toute confiance ou politique de ressource ouverte hors du compte.
  - GuardDuty (essai de 30 jours, puis faible coût sur un petit compte), avec une règle EventBridge des constats de sévérité ≥ 7 vers le sujet SNS du compte.
  - Une règle EventBridge sur les événements de gestion `StopLogging`, `DeleteTrail`, `UpdateAssumeRolePolicy`, `CreateRole` et `PutRolePolicy` vers le même sujet.
  - Refuser à la CI la modification de la piste (voir SEC-F1).
- **Solution alternative :** au minimum, Access Analyzer et une seule règle EventBridge sur `StopLogging`/`DeleteTrail` (coût nul).
  - Avantages : quasi gratuit, simple.
  - Inconvénients : pas de détection comportementale.
  - Effort S. Impact : cost − (quelques €/mois au plus avec GuardDuty), operational-excellence +.

### [MEDIUM] SEC-F12 — Le motif de la limite (`rag-*-runtime`…) déborde la liste du coupe-circuit, et la confiance des rôles reste réécrivable par la CI sans condition
- **Preuve :**
  - La limite autorise `bedrock:InvokeModel` à tout rôle `rag-*-api`, `rag-*-runtime` ou `rag-*-tools` (`infra/shared/main.tf:9`, `:82-96`).
  - Le coupe-circuit protège seulement les rôles NOMMÉS dans les contrats existants (`infra/account/main.tf:19-25`, `infra/modules/budget-guard/main.tf:130-135`).
  - La CI peut créer tout rôle de ces motifs (`infra/shared/main.tf:12-13`, `:164` ; `infra/modules/github-oidc/main.tf:193-194`, `:226-239`).
  - La CI peut réécrire la confiance d'un rôle géré sans aucune condition (`iam:UpdateAssumeRolePolicy`, `infra/modules/github-oidc/main.tf:201-209`).
  - L'ADR affirme « tous protégés par le coupe-circuit » (`docs/adr/0087-securite-des-roles-et-des-conversations.md:78`).
  - Aucun contrôle du simulateur ne couvre ces deux cas (`scripts/simulate_iam.py:66-98`).
- **Impact :** deux voies restent ouvertes à un job compromis.
  1. Créer `rag-x-runtime`, sous la limite et avec une confiance vers un compte externe. Ce rôle peut appeler Bedrock sans que le coupe-circuit le voie, ce qui contredit le but de l'ADR-0087.
  2. Réécrire la confiance de `rag-dev-runtime` vers un compte externe : on obtient une porte dérobée persistante, qui survit à la session de la CI. Elle reste plafonnée par la limite, mais ce plafond comprend la lecture de la mémoire des visiteurs (`infra/shared/main.tf:127-132`) et l'appel de la Gateway, que sa politique de ressource accepte pour ce rôle.

  Gravité tempérée par `DEV_DEPLOY_ENABLED=false` et Bedrock suspendu.
- **Recommandation :**
  - Une seule source pour les deux listes : dans la limite, `aws:PrincipalArn` en noms EXACTS (`rag-dev-runtime`, `rag-prod-runtime`…), calculés à partir des environnements et des composants que lit la couche `account`. Ou bien le coupe-circuit appliqué par motif.
  - Retirer `iam:UpdateAssumeRolePolicy` du rôle de déploiement : les confiances sont statiques (principaux de service) et peuvent rester à l'administrateur.
  - Ajouter les deux cas à `scripts/simulate_iam.py`.
  - Compter sur Access Analyzer (SEC-F3) pour signaler toute confiance externe.
- **Solution alternative :** une étiquette de rôle (`rag:breaker = protected`), exigée par la limite (`aws:PrincipalTag`) et posée par la seule couche `account`, qui refuse à la CI `iam:TagRole` sur cette clé.
  - Avantages : un rôle non protégé ne peut pas appeler Bedrock, quel que soit son nom.
  - Inconvénients : un mécanisme de plus à comprendre et à tester.
  - Effort S. Impact : cost + (coupe-circuit fiable).

### [MEDIUM] SEC-F13 — En dev, le contenu des conversations reste 14 jours dans les traces, contrairement à l'avis de la page publique
- **Preuve :**
  - `infra/envs/dev/agent/terraform.tfvars:8` (`trace_content = true`).
  - `infra/layers/agent/main.tf:57-73` : sans masquage, `gen_ai.input.messages` (la question), `gen_ai.output.messages` et les arguments et résultats d'outils sont envoyés.
  - Conservation de 14 jours dans le groupe du Runtime (`infra/modules/agent-runtime/variables.tf:103-107`, `docs/adr/0085-agentcore-observability.md:69`).
  - Contenu constaté : `docs/adr/0085-agentcore-observability.md:50`.
  - La page publique annonce le contraire : « conservée 7 jours au plus » (`web/index.html:37`), « « Nouvelle conversation » les efface immédiatement » (`web/index.html:58`), et « Nos journaux techniques ne contiennent que des mesures […], jamais le contenu » (`web/index.html:59`).
  - Dev est le seul environnement déployé, servi au public derrière CloudFront (`infra/envs/dev/edge/terraform.tfvars`).
- **Impact :** les questions des visiteurs, texte libre où peuvent figurer des données personnelles, restent 14 jours dans CloudWatch, et le bouton « Nouvelle conversation » ne les efface pas. L'avis de confidentialité est donc inexact (transparence, minimisation au sens du RGPD). Même pendant la suspension de Bedrock, la question est tracée sur le span du modèle en erreur. Le rôle de plan ne peut pas la lire (SEC-F7), mais l'administrateur et le rôle de déploiement le peuvent (SEC-F1).
- **Recommandation :** mettre `trace_content = false` sur tout environnement public, et réserver le contenu à un environnement d'évaluation non exposé ou à l'agent local (les évaluations, ADR-0086, fonctionnent sur l'agent local). À défaut, corriger l'avis de la page et ramener la conservation du groupe du Runtime à 7 jours au plus en dev.
- **Solution alternative :** garder le contenu, mais seulement pour les sessions de test : l'identifiant de session porte un préfixe réservé au testeur, et le masquage s'applique à toutes les autres.
  - Avantages : les évaluations sur dev restent possibles.
  - Inconvénients : de la logique dans le conteneur, un risque d'erreur de configuration.
  - Effort S. Impact : operational-excellence − (moins de contenu pour déboguer en dev).

### [MEDIUM] SEC-F4 — Un seul rôle de déploiement pour dev et prod, dans un même compte
- **Preuve :** `infra/shared/main.tf:157` (`deploy_environments = ["dev", "prod"]`) ; `infra/modules/github-oidc/main.tf:30` (une confiance pour toute la liste) ; `.github/workflows/deploy-prod.yml:32`, `:38` (même rôle `github-rag-ci-deploy`) ; motifs `rag-*` communs aux deux environnements (`infra/shared/main.tf:9`, `:12-13`). Critère : SEC01-BP01, https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html
- **Impact :** la seule barrière entre dev et prod est la règle d'approbation de l'environnement GitHub `prod`, non vérifiable ici. Un job de dev a les mêmes droits sur la prod, et les constats SEC-F1 et SEC-F12 valent pour les deux environnements.
- **Recommandation :** à la réécriture de la CI (P8.14), un rôle de déploiement par environnement (confiance `environment:dev` ou `environment:prod` seulement), avec des motifs `rag-<env>-*` dans `managed_role_name_patterns` et dans la limite ; à terme, un compte dédié à la prod.
- **Solution alternative :** compte séparé pour la prod (Organizations, SCP).
  - Avantages : vraie frontière, SCP possibles (qui rendraient aussi SEC-F12 plus simple à fermer).
  - Inconvénients : mise en place d'Organizations, coût de gestion.
  - Effort M. Impact : cost ±, operational-excellence −.

### [MEDIUM] SEC-F5 — Un seul visiteur peut saturer l'API publique
- **Preuve :** `infra/envs/dev/bff/terraform.tfvars:6` (concurrence réservée 1) ; `infra/layers/edge/variables.tf:18-22` (30 requêtes par IP sur 5 minutes) ; `infra/modules/web-acl/main.tf:41-62`.
- **Impact :** inchangé depuis le 2026-10-21, avec le BFF à la place de l'ancienne Lambda. Sous la limite WAF, une ou deux IP occupent l'unique exécution, et les autres visiteurs reçoivent des refus. Chaque identifiant de session neuf réveille en plus une microVM. Le coût reste borné ; c'est la disponibilité qui cède.
- **Recommandation :** en prod, une concurrence de 3 à 5 associée au plafond budgétaire ; une limite de débit propre à `/api/*` dès qu'un palier WAF le permet ; un message d'attente sur les réponses 429 et 503.
- **Solution alternative :** AWS WAF Challenge/CAPTCHA sur `/api/ask`.
  - Avantages : bloque l'automatisation simple.
  - Inconvénients : indisponible dans le forfait gratuit (ADR-0051), coût par défi.
  - Effort M. _Renvoi : reliability (03), performance-efficiency (04)._

### [LOW] SEC-F2 — Le job d'évaluation utilise le rôle de déploiement et installe le laboratoire (en sommeil)
- **Preuve :** `.github/workflows/deploy-dev.yml:145-150` ; `pyproject.toml:47` ; suspendu par `.github/workflows/deploy-dev.yml:51`, mais `workflow_dispatch` (`:15`) passe toujours.
- **Impact :** inchangé dans le code. Sévérité abaissée parce que le workflow est suspendu et doit être réécrit à P8.14. Un lancement manuel exécuterait encore les dépendances du laboratoire avec PowerUserAccess.
- **Recommandation :** dans la réécriture, un rôle d'évaluation dédié (`bedrock-agentcore:InvokeAgentRuntime` sur l'endpoint, ou appel par CloudFront) et `uv sync --frozen --no-default-groups --group runtime`.

### [LOW] SEC-F6 — Politique TLSv1 côté visiteurs
- **Preuve :** `infra/modules/frontend/main.tf:205-207`, `:214` ; https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html
- **Impact :** inchangé ; risque faible, accepté par l'ADR-0032.
- **Recommandation :** en prod, un domaine propre, un certificat ACM et `TLSv1.2_2021` au minimum.
- **Solution alternative :** aucune sans domaine propre ; l'approche actuelle convient à une démo.

### [LOW] SEC-F7 — Le rôle de plan garde ReadOnlyAccess hors des conversations (partiellement corrigé)
- **Preuve :** refus ajoutés : `infra/modules/github-oidc/main.tf:88-139`, `infra/shared/main.tf:160-161`. Reste ReadOnlyAccess (`infra/modules/github-oidc/main.tf:64-67`), appliqué au code non fusionné (`.github/workflows/pull-request.yml:67-86`). L'état de la couche `account` contient l'adresse d'alerte, lue par une source de données (`infra/account/main.tf:7-9`, `:74`).
- **Impact :** une PR ne lit plus les conversations. Elle lit encore les objets S3 de l'état (dont l'adresse e-mail d'alerte), les journaux Lambda sans contenu et toute la configuration. Atténuation : PR des forks sans jeton OIDC, sujet immuable.
- **Recommandation :** refuser `s3:GetObject` hors du bucket d'état ; à terme, partir de ViewOnlyAccess complété des lectures dont Terraform a besoin.

### [LOW] SEC-F8 — Intégrité de la chaîne de livraison incomplète
- **Preuve :** `.github/workflows/deploy-dev.yml:99`, `scripts/push-image.sh:34` (`--provenance=false --sbom=false`, y compris pour l'image du Runtime) ; `.github/workflows/pull-request.yml:43-44` (terraform-docs sans vérification d'empreinte). Les protections de branche et d'environnement sont configurées dans GitHub, absentes du dépôt. Critère : SEC06-BP06, https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sec_protect_compute_validate_software_integrity.html
- **Impact :** aucune attestation ne relie l'image `rag-agent`, poussée à la main, à son commit.
- **Recommandation :** vérifier le SHA-256 de terraform-docs. Pour l'image du Runtime, qui n'est pas soumise à la contrainte « un seul manifeste » de Lambda, réactiver provenance et SBOM, ou utiliser `actions/attest-build-provenance` dans la future CI. Codifier les protections GitHub (ruleset).

### [LOW] SEC-F9 — Résultats de l'analyse ECR non exploités
- **Preuve :** `infra/modules/container-registry/main.tf:13-15` (analyse basique à l'envoi) ; deux dépôts (`infra/shared/main.tf:16-33`) ; aucune règle EventBridge dans `infra/`.
- **Impact :** une CVE critique de `python:3.13-slim` serait détectée, puis ignorée.
- **Recommandation :** une règle EventBridge « ECR Image Scan » (CRITICAL/HIGH) vers le sujet SNS du compte, ou une vérification bloquante avant `apply` de la couche `agent`.

### [LOW] SEC-F10 — Les clés LangFuse restent sous `aws/ssm`, sans seconde barrière ni rotation
- **Preuve :** `infra/shared/main.tf:145-149` (la limite autorise encore `/rag/*/langfuse/*`) ; `infra/modules/github-oidc/main.tf:69-86` ; PowerUserAccess du rôle de déploiement (`infra/modules/github-oidc/main.tf:175-178`).
- **Impact :** inchangé, borné à l'ancienne Lambda. AgentCore n'a aucun secret. Le constat sera sans objet après le retrait de LangFuse à P8.14 ; il faudra alors retirer aussi `ReadOwnSecrets` de la limite.
- **Recommandation :** à P8.14, supprimer les paramètres, le droit de la limite et le refus devenu inutile.

### [INFO] SEC-F11 — Incohérence sur la visibilité du dépôt
- **Preuve :** `infra/layers/observability/main.tf:36` et `docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md:17`, `:27` (« dépôt public ») contre `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:9` (« privé »).
- **Impact :** plusieurs atténuations reposent sur un dépôt privé : plans publiés en commentaire (`.github/workflows/pull-request.yml:107-132`), compte, ARN et noms de rôles dans les workflows.
- **Recommandation :** confirmer le statut, corriger les textes ; si le dépôt est public, ne publier dans les commentaires que le résumé du plan.

### [INFO] SEC-F14 — L'identifiant de session est la seule clé de la conversation
- **Preuve :** `src/rag_bff/handler.py:30-32`, `:91-111` (toute chaîne de 33 à 100 caractères est acceptée, y compris pour `/api/forget`) ; `src/rag_app/memory.py:20` (un seul acteur `visitor`) ; `web/app.js:85-97` (`crypto.randomUUID()` dans `sessionStorage`).
- **Impact :** qui connaît l'identifiant peut relire la conversation (en demandant à l'agent ses échanges précédents) ou l'effacer. L'identifiant est aléatoire (UUID v4), garde le temps d'un onglet et n'est pas journalisé par le BFF : risque faible, cohérent avec une démo anonyme. Un attaquant peut aussi choisir ses identifiants (fixation de session), sans gain réel.
- **Recommandation :** ne jamais journaliser ni tracer l'identifiant en clair (vérifier les attributs de span quand Bedrock reviendra) ; garder la fenêtre de relecture courte. Le test d'intrusion reporté devra couvrir ce point.

## Grille de critères
| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SEC-01 | IAM au moindre privilège | Partial | Exemplaire pour les rôles d'exécution : `infra/modules/agent-runtime/main.tf:52-132`, `infra/modules/agentcore-gateway/main.tf:50-73`, `infra/modules/bff/main.tf:62-82`, limite `infra/shared/main.tf:39-150`. Restent PowerUserAccess `infra/modules/github-oidc/main.tf:175-178` (SEC-F1), une confiance réécrivable `:201-209` (SEC-F12), ReadOnlyAccess `:64-67` (SEC-F7) |
| SEC-02 | Pas d'identifiants de longue durée ; SSM, rôles | Met | `infra/modules/github-oidc/main.tf:13-54` ; AgentCore sans secret (identités IAM seulement) ; `infra/account/main.tf:7-9` ; `.pre-commit-config.yaml:15-21` |
| SEC-03 | Chiffrement au repos | Met | `infra/account/main.tf:203-210` (piste) ; `infra/modules/container-registry/main.tf:19-21` ; mémoire sous clé AWS (`infra/layers/agent/main.tf:75-83`) ; `infra/bootstrap/main.tf` (état chiffré, inchangé) |
| SEC-04 | TLS imposé, pas de point d'accès en clair | Partial | `infra/modules/frontend/main.tf:168-169`, `:177`, `:190` ; `infra/account/main.tf:267-282` ; SigV4 sur HTTPS vers le Runtime et la Gateway (`src/rag_app/gateway.py:60-70`) ; TLSv1 côté visiteurs `infra/modules/frontend/main.tf:205-207` (SEC-F6) |
| SEC-05 | Segmentation et exposition minimale du réseau | Met | Aucun VPC ni port ouvert ; Runtime en `PUBLIC` pour la sortie seulement, entrée par SigV4 et politique de ressource (`infra/modules/agent-runtime/main.tf:162-165`, `:194-217`) |
| SEC-06 | Pas d'exposition publique des données et des surfaces d'administration | Met | `infra/modules/agent-runtime/main.tf:194-217` ; `infra/modules/agentcore-gateway/main.tf:138-161` ; `infra/account/main.tf:188-201` ; `infra/modules/frontend/main.tf:46-59` (blocage public au niveau du compte non vérifiable) |
| SEC-07 | Clés KMS gérées par le client et rotation, si pertinent | Partial | Absence motivée (corpus public, fichiers de la piste signés) : `infra/account/main.tf:184`, `:329` ; clés AWS pour la mémoire et la Gateway (`infra/modules/agentcore-gateway/main.tf:125-126`) ; pas de clé dédiée aux SecureString (SEC-F10) |
| SEC-08 | Authentification et autorisation des points d'accès exposés | Partial | Chaîne interne entièrement authentifiée et autorisée : `infra/modules/bff/main.tf:153-158`, `infra/modules/frontend/main.tf:219-237`, `infra/modules/agent-runtime/main.tf:194-217`, `infra/modules/agentcore-gateway/main.tf:120-123`, `:138-161`. Façade `/api/*` anonyme par conception, saturable (SEC-F5) ; session portée par le seul identifiant (SEC-F14) |
| SEC-09 | Validation des entrées, protection contre les injections | Met | `src/rag_bff/handler.py:73-111` ; `src/rag_app/agent.py:56-57`, `:144` ; `src/rag_tools/tools.py:47-58` ; Cedar `infra/layers/gateway/policies/get_article.cedar.tftpl` ; `web/index.html:8-9` ; `infra/modules/web-acl/main.tf:64-108` |
| SEC-10 | Contrôles de détection (CloudTrail, Config, GuardDuty, Security Hub) | Partial | Piste `infra/account/main.tf:292-332` ; ni GuardDuty, ni Access Analyzer, ni alerte, piste neutralisable (SEC-F3) |
| SEC-11 | Gestion des vulnérabilités des dépendances et de l'image | Partial | `.pre-commit-config.yaml:68-82` (deux ensembles, une exception motivée par `docs/adr/0085-agentcore-observability.md:58-60`) ; `Dockerfile.runtime:11`, `:14` ; `.github/dependabot.yml` ; résultats ECR ignorés (SEC-F9) ; laboratoire installé dans le job d'évaluation (SEC-F2) |
| SEC-12 | Secrets jamais journalisés ; données personnelles | Partial | Bon : `src/rag_bff/handler.py:159-161`, `src/rag_tools/handler.py:70-72`, `infra/layers/agent/main.tf:57-73` (hors dev), `infra/account/main.tf:161-174`. Écart : contenu gardé 14 jours dans les traces de dev, contraire à l'avis `web/index.html:37`, `:58-59` (SEC-F13) |
| SEC-13 | Authenticité des webhooks et rappels | N/A | Aucun webhook ni rappel entrant : seules entrées `/api/ask`, `/api/forget`, `/api/health` (`src/rag_bff/handler.py:119-124`) |
| SEC-14 | Sécurité de la CI/CD | Partial | Permissions minimales et OIDC : `.github/workflows/pull-request.yml:14-15`, `:67-70` ; actions par SHA ; garde-fous IAM simulés (`scripts/simulate_iam.py:66-98`), mais pas en CI (`docs/adr/0087-securite-des-roles-et-des-conversations.md:83`) ; SEC-F2, SEC-F8 |
| SEC-15 | Rayon d'impact contenu (rôles par service, frontières de compte et de réseau) | Partial | Un rôle par composant, limite commune, politiques de ressource : `infra/modules/agent-runtime/main.tf:45-50`, `infra/modules/agentcore-gateway/main.tf:43-48`, `infra/modules/bff/main.tf:55-60` ; compte unique et déployeur commun à dev et prod (SEC-F4) |

Calcul :
- Met : SEC-02, SEC-03, SEC-05, SEC-06, SEC-09, soit 8,5 points de poids.
- Partial : SEC-01, SEC-04, SEC-07, SEC-08, SEC-10, SEC-11, SEC-12, SEC-14, SEC-15, soit 11,5 × 0,5 = 5,75.
- Crédits : 14,25 sur 20,0 de poids applicables (SEC-13 N/A exclu), soit **71/100**, maturité 3.

## Améliorations prioritaires
| priorité | action | effort |
|----------|--------|--------|
| P1 | `trace_content = false` sur tout environnement public, ou avis de la page corrigé et conservation ≤ 7 jours (SEC-F13) | S |
| P1 | Noms exacts des rôles protégés dans la condition Bedrock de la limite (une seule source avec la couche `account`) ; retirer `iam:UpdateAssumeRolePolicy` de la CI ; cas ajoutés au simulateur (SEC-F12) | S |
| P1 | IAM Access Analyzer (accès externe), règle EventBridge sur `StopLogging`/`DeleteTrail`/`UpdateAssumeRolePolicy`/`CreateRole` vers SNS, GuardDuty (SEC-F3) | S |
| P2 | Refus explicites pour le déployeur (Bedrock, mémoire, journaux de contenu, piste) puis, à P8.14, politique par service à la place de PowerUserAccess (SEC-F1) | M |
| P2 | Un rôle de déploiement par environnement, motifs `rag-<env>-*` (SEC-F4) | M |
| P2 | `scripts/simulate_iam.py` lancé par la CI (job de plan ou job planifié) | S |
| P2 | Concurrence et limite de débit adaptées en prod ; message d'attente sur 429/503 (SEC-F5) | S |
| P3 | Réécriture de l'évaluation dans la CI de P8.14 avec un rôle dédié et l'installation minimale (SEC-F2) | S |
| P3 | Alerte sur les résultats ECR CRITICAL/HIGH des deux dépôts (SEC-F9) ; empreinte de terraform-docs, provenance et SBOM de l'image du Runtime, protections GitHub codifiées (SEC-F8) | S |
| P3 | Au retrait de LangFuse (P8.14) : paramètres, `ReadOwnSecrets` de la limite et refus associés (SEC-F10) | S |
| P3 | Restreindre ReadOnlyAccess du rôle de plan (SEC-F7) ; domaine propre et TLSv1.2_2021 en prod (SEC-F6) ; visibilité du dépôt (SEC-F11) ; date de revue pour l'exception CVE-2026-114603 | M |

## Notes et hypothèses
- Mode statique : ni l'état réel des ressources, ni la configuration du compte, ni les réglages GitHub n'ont été vérifiés. Les constats de l'ADR-0087 (simulation 28/28, AccessDenied de l'administrateur sur le Runtime) sont repris comme preuves documentaires, sans les rejouer.
- Couverture : modules et couches AgentCore (agent-runtime, agentcore-gateway, bff, rag-tools, account, shared, github-oidc, budget-guard, edge, web-acl, frontend), code `src/rag_bff`, `src/rag_app` (runtime, memory, handler, gateway), `src/rag_tools`, `web/`, workflows, pre-commit, `Dockerfile.runtime`, `scripts/simulate_iam.py`, `scripts/push-image.sh`, ADR-0085 et ADR-0087. Non relus en profondeur : couches `data`, `observability`, prod (aucune ressource), scripts du cycle de vie.
- Analyseurs repris du paquet de contexte : checkov (527/0/108 exceptions, relues sur les points de sécurité : celles de la piste, du BFF, des outils et de la façade sont motivées), tflint (vide), pip-audit (une CVE acceptée). trivy, tfsec et gitleaks ne sont pas installés sur le poste ; gitleaks tourne en pre-commit.
- Le comportement exact de certaines clés de condition IAM sur `UpdateAssumeRolePolicy` n'a pas pu être confirmé faute de documentation consultable. Le constat SEC-F12 repose sur le fait vérifiable que le code ne pose aucune condition sur cette action.
- Injection de prompt : l'impact reste borné (outils en lecture seule sur un corpus public, Cedar, rendu en texte, CSP stricte). Il sera mesuré par le test d'intrusion, reporté par décision.
- Correction d'arithmétique du score précédent : voir l'encadré en tête de fichier.
