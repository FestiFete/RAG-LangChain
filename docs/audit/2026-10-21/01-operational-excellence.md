# Excellence opérationnelle — Audit

**Score :** 68/100  **Maturité :** 3 (Defined)  **Couverture :** 85 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Ce pilier évalue la capacité à exploiter, surveiller et améliorer en continu la charge de travail : opérations sous forme de code, CI/CD et sûreté des mises en production, journaux, métriques, traces, alarmes, procédures d'exploitation, contrôles de santé, parité des environnements, tests comme portes de publication, boucle de retour d'expérience, étiquetage et tableaux de bord.

Hors périmètre (renvois) : la capacité à faire évoluer le code dans la durée relève de la **Maintenabilité (12)** ; la tolérance aux pannes, le RTO/RPO et le multi-AZ relèvent de la **Fiabilité (03)** ; la structure de l'IaC et les conventions Terraform relèvent de **Terraform (08)**. Les scripts du laboratoire (V1-V4, à la racine) sont exclus, sauf `evaluate.py` et `call_api.py`, que la CI utilise.

Ancrage dans la documentation AWS (serveur MCP AWS, `search_documentation`) :
- principes de conception du pilier (opérations sous forme de code ; changements fréquents, petits et réversibles ; affiner les procédures ; anticiper les pannes ; apprendre des incidents) : https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/welcome.html et https://aws.amazon.com/blogs/apn/the-6-pillars-of-the-aws-well-architected-framework/
- OPS08-BP04, créer des alertes exploitables : https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/ops_workload_observability_create_alerts.html
- OPS06-BP04, automatiser les tests et le retour arrière (« transactions utilisateur synthétiques après le déploiement, vérification, retour arrière en cas d'échec ») : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html
- OPS09-BP06 / OPS10-BP02 (« chaque alerte doit avoir un runbook ou un playbook associé ») / OPS11-BP02 (analyse après incident) : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/ops_operations_health_ops_outcome_alerts.html
- Sondes CloudWatch Synthetics (disponibilité et latence d'un point d'accès) : https://repost.aws/knowledge-center/cloudwatch-synthetics-performance

## Points forts

- **Toute l'infrastructure est décrite en Terraform, en couches à états séparés.** Les couches communiquent par des contrats SSM. Chaque application passe par un plan enregistré, puis par l'application de ce plan et de lui seul : rien ne peut changer entre ce qui est affiché et ce qui est appliqué. _Preuves : `scripts/apply-layer.sh:20`, `scripts/apply-layer.sh:37`, `infra/envs/dev/app/main.tf:11-20`._
- **Le déploiement suit une logique GitOps traçable.** La version en service est une ligne commitée (`image_tag`), résolue en empreinte sha256. Une étiquette absente fait échouer le plan. _Preuves : `infra/envs/dev/app/terraform.tfvars:1-2`, `infra/envs/dev/app/main.tf:31-34`, `infra/envs/dev/app/main.tf:46`, `infra/modules/container-registry/main.tf:10`._
- **La CI/CD est sans clé AWS (OIDC).** Chaque PR reçoit le plan des 5 couches en commentaire et passe un pre-commit identique au poste (fmt, validate, tflint, checkov, actionlint, gitleaks, pytest, pip-audit). Un apply n'est jamais interrompu par un autre déploiement. _Preuves : `.github/workflows/pull-request.yml:54-57`, `.github/workflows/pull-request.yml:59-118`, `.github/workflows/deploy-dev.yml:15-17`, `.pre-commit-config.yaml:44-63`._
- **Un garde-fou qualité déterministe tourne après chaque déploiement en dev.** Il exige zéro erreur, une recherche ≥ 90 %, des mots-clés ≥ 85 % et des citations ≥ 90 %, et sort en code 1 sinon. _Preuves : `evaluate.py:143`, `evaluate.py:207-215`, `evaluate.py:228-229`, `.github/workflows/deploy-dev.yml:130-133`._
- **Les journaux sont en JSON natif Lambda, avec `request_id`, sans le contenu des questions.** Les bibliothèques tierces sont limitées au niveau WARNING. _Preuves : `infra/modules/rag-api/main.tf:116-121`, `src/rag_app/handler.py:30-33`, `src/rag_app/handler.py:151-155`._
- **Des métriques métier sont tirées des journaux, et 6 alarmes sont reliées à SNS.** Elles couvrent notamment les 500 interceptées (invisibles pour `AWS/Lambda Errors`) et le coût Bedrock estimé par calcul de métriques. Un tableau de bord couvre Lambda, CloudFront, WAF et les dernières erreurs. _Preuves : `infra/modules/observability/main.tf:51-57`, `infra/modules/observability/main.tf:99-114`, `infra/modules/observability/main.tf:168-206`, `infra/modules/observability/main.tf:213-291`._
- **Un coupe-circuit budgétaire automatique a été testé de bout en bout, procédure de remise en état comprise.** _Preuves : `infra/modules/budget-guard/main.tf:118-127`, `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:42-43`._
- **Une boucle d'apprentissage réelle existe.** Les incidents vécus (suspension de Bedrock, données de coût absentes) sont consignés avec leurs leçons et intégrés aux ADR. _Preuves : `APPRENTISSAGE.md:3811-3823`, `docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md:32`, `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:21-23`._

## Faiblesses / constats

### [MEDIUM] OPS-F1 — Une panne en amont de la Lambda (CloudFront, OAC, WAF, page) ne déclenche aucune alerte
- **Preuves :**
  - Toutes les alarmes portent sur la Lambda et sont en `treat_missing_data = "notBreaching"` : `infra/modules/observability/main.tf:93`, `:109`, `:127`, `:145`, `:161`, `:174`.
  - CloudFront et WAF apparaissent au tableau de bord seulement (`infra/modules/observability/main.tf:260-279`), un choix documenté dans `docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md:35`.
  - `/api/health` n'est sondé par rien : `src/rag_app/handler.py:128-129` ne l'appelle qu'à la main, via `call_api.py:66-67`.
  - La vérification après déploiement appelle directement la Function URL et contourne la façade publique : `call_api.py:27-30`, `evaluate.py:126-131`.
- **Impact :** si CloudFront, l'OAC, le WAF ou la page tombent (mauvaise configuration de `edge`, règle WAF trop large, origine mal routée), aucune invocation n'atteint la Lambda. Les alarmes restent donc à OK et la démo publique peut être hors service sans que personne ne soit prévenu. C'est l'écart que vise OPS06-BP04 (transactions synthétiques après déploiement) et OPS08-BP04.
- **Recommandation :**
  - ajouter une alarme `5xxErrorRate` de CloudFront (fournisseur `us_east_1`, déjà déclaré dans `infra/envs/dev/edge/providers.tf:17-18`) vers le sujet SNS ;
  - sonder le parcours public : `GET https://<distribution>/api/health` et la page, en suivant le statut HTTP et la latence ;
  - après déploiement, ajouter une vérification par CloudFront, en plus de l'évaluation par la Function URL.
- **Solution alternative :** une sonde CloudWatch Synthetics (modèle « heartbeat », une exécution par heure) avec une alarme sur `SuccessPercent`.
  - Pour : service géré, captures, métriques natives, alarme dans le même sujet SNS.
  - Contre : environ 0,9 $/mois à une exécution par heure (720 exécutions), un rôle IAM et un bucket S3 en plus.
  - Variante gratuite : un workflow GitHub Actions planifié (`schedule`) qui interroge l'URL publique et échoue, donc notifie.
  - Effort S. Impact : fiabilité +, coût ≈ 0 à 1 $/mois.

### [MEDIUM] OPS-F2 — Déploiement en place, sans bascule progressive ni retour arrière automatique ; le garde-fou s'exécute après la mise en service
- **Preuves :**
  - La fonction n'est ni versionnée ni servie par un alias (pas de `publish`, pas de `qualifier` sur la Function URL) : `infra/modules/rag-api/main.tf:96-130`, `infra/modules/rag-api/main.tf:134-138`.
  - L'évaluation s'exécute après l'apply : `.github/workflows/deploy-dev.yml:113-133`.
  - Le retour arrière automatique est écarté pour dev (`docs/adr/0058-ci-deploiement-en-dev-gitops-garde-fou-qualite.md:31`).
  - Le retour arrière passe par un commit, puis toute la chaîne de déploiement : `docs/adr/0058-ci-deploiement-en-dev-gitops-garde-fou-qualite.md:16`, `:38`.
- **Impact :** en dev, le risque est accepté et justifié (diagnostic). La prod réutilisera les mêmes modules (ADR-0028). Une image défectueuse y servirait donc 100 % du trafic public jusqu'à la fusion d'une PR de retour et la fin du pipeline, soit plusieurs minutes, retour arrière manuel compris. C'est contraire à OPS06-BP04 (retour arrière automatique vers le dernier état sain).
- **Recommandation :** avant P7, publier une version par déploiement (`publish = true`) et pointer la Function URL sur un alias `live` (`qualifier`). Le pipeline évalue la nouvelle version (appel qualifié) avant de déplacer l'alias. Retour arrière : repointer l'alias sur la version précédente (quelques secondes, sans reconstruction).
- **Solution alternative :** CodeDeploy pour Lambda (`LambdaCanary10Percent5Minutes`), avec retour arrière sur les alarmes `internal-errors` et `lambda-errors`.
  - Pour : bascule progressive gérée, retour arrière sur alarme.
  - Contre : une application CodeDeploy, des crochets et un rôle en plus ; le trafic d'une démo est trop faible pour qu'un canari soit statistiquement significatif.
  - Effort M. Impact : fiabilité +, coût ≈ 0.
  - Pour ce trafic, l'alias avec évaluation avant bascule (recommandation ci-dessus) suffit.

### [MEDIUM] OPS-F3 — Couches appliquées hors pipeline et aucune détection de dérive planifiée ; une dérive à impact réel a déjà eu lieu
- **Preuves :**
  - Le pipeline n'applique que data, app et edge : `.github/workflows/deploy-dev.yml:6`, `:102-108`.
  - `observability` reste appliquée à la main par choix (`docs/adr/0059-dependances-a-jour-et-sures-dependabot-pip-audit.md:30`) ; `shared` et `bootstrap` ne sont appliquées par aucun workflow.
  - Les workflows n'ont aucun déclencheur planifié : `.github/workflows/pull-request.yml:6-8`, `.github/workflows/deploy-dev.yml:9-13`.
  - Dérive observée : un `terraform apply -var monthly_budget_usd=0.01` lancé depuis le poste (`APPRENTISSAGE.md:3805`) n'a été vu qu'au plan d'une PR suivante (`APPRENTISSAGE.md:3920`).
- **Impact :** les applications manuelles se font avec l'identité SSO AdministratorAccess du poste (roadmap P0), sans trace dans GitHub. La dérive n'est détectée qu'à l'ouverture d'une PR. Le cas du budget à 0,01 $ aurait coupé Bedrock dès le premier centime du mois suivant (`APPRENTISSAGE.md:4021-4024`).
- **Recommandation :**
  - créer un workflow `drift` planifié (`schedule`, quotidien) qui lance `plan -detailed-exitcode -lock=false` sur les 5 couches avec le rôle de lecture seule `github-rag-ci-plan` et échoue (donc notifie) sur le code 2 ;
  - réintégrer `observability` au pipeline derrière un environnement GitHub à approbation manuelle : l'« application consciente » voulue par l'ADR-0059, mais tracée.
- **Solution alternative :** AWS Config avec des règles de conformité. Plus lourd et payant (environ 0,003 $ par élément de configuration enregistré), et redondant avec le plan Terraform. Le plan planifié est la meilleure option ici. Effort S.

### [MEDIUM] OPS-F4 — Pas de runbook consolidé ; les alarmes ne renvoient à aucune procédure
- **Preuves :**
  - La documentation d'exploitation est encore à faire (P7) : `docs/roadmap-production.md:155`.
  - Les procédures critiques sont dispersées dans les ADR et le journal. Exemple : remise en état du coupe-circuit, dont l'ordre est piégeux (`docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:19`, `:43`).
  - Les descriptions d'alarmes ne pointent vers aucune procédure : `infra/modules/observability/main.tf:84`, `:101`, `:119`, `:153`.
- **Impact :** OPS10-BP02 demande une procédure par alerte. Aujourd'hui, le savoir d'exploitation est dans la tête de l'auteur et dans un journal de plus de 4 000 lignes. Une erreur de remise en état (réinitialiser l'action avant de remonter le budget) laisse le service coupé.
- **Recommandation :** écrire `docs/exploitation.md` avec une section par alarme (symptôme, requête Logs Insights, actions, retour à la normale). Y ajouter : retour arrière d'image, rotation des clés LangFuse (`scripts/put_langfuse_keys.py`), remise en état du coupe-circuit, invalidation CloudFront, reprise après levée de la suspension Bedrock. Mettre le lien du runbook dans chaque `alarm_description`.
- **Solution alternative :** des documents SSM Automation pour les remédiations répétables (par exemple le reset du coupe-circuit dans le bon ordre). Pour : exécution sans erreur d'ordre. Contre : plus de code IAM et de documents à maintenir pour un seul exploitant. Effort S pour le runbook, M pour l'automatisation.

### [LOW] OPS-F5 — Corrélation incomplète entre journaux, traces LangFuse et visiteur
- **Preuves :**
  - Le `request_id` est journalisé et renvoyé (`src/rag_app/handler.py:124`, `:156`), mais il n'est pas transmis à la trace LangFuse, qui ne porte que les étiquettes `api` et l'environnement : `src/rag_app/tracing.py:42-49`.
  - La page n'affiche pas le `request_id` en cas d'erreur : `web/app.js:97`, `web/app.js:132-133`.
  - Pas de X-Ray (exception motivée CKV_AWS_50, `infra/modules/rag-api/main.tf:127`).
- **Impact :** relier une ligne `internal_error` de CloudWatch à sa trace LangFuse oblige à rapprocher les horodatages ; un visiteur ne peut pas citer d'identifiant.
- **Recommandation :** ajouter le `request_id` aux étiquettes (ou à l'identifiant de session) de la trace LangFuse, en vérifiant que le masquage ne l'efface pas, et l'afficher discrètement dans le message d'erreur de la page.

### [LOW] OPS-F6 — Le workflow de déploiement ne réexécute pas les tests ; la porte repose sur une protection de branche non codifiée
- **Preuves :**
  - Tout push sur `develop` déclenche le déploiement, sans dépendre des contrôles de la PR : `.github/workflows/deploy-dev.yml:9-13`, `:28-33`.
  - pytest et pre-commit ne tournent que dans le workflow des PR : `.github/workflows/pull-request.yml:54-57`.
  - La protection de branche (contrôles obligatoires) n'est ni décrite dans le dépôt ni vérifiable en mode statique.
- **Impact :** un push direct ou une fusion forcée déploierait du code non testé ; le garde-fou ne s'exécute qu'après la mise en service.
- **Recommandation :** codifier un *ruleset* GitHub (contrôles obligatoires « Contrôles (pre-commit) » et plans, interdiction du push direct), par exemple avec le fournisseur Terraform `integrations/github` ou une commande `gh api` documentée. À défaut, ajouter un job `pytest` en tête de `deploy-dev`.

### [LOW] OPS-F7 — Paramètres d'exploitation dupliqués entre couches
- **Preuves :**
  - Le seuil d'alarme de latence dérive d'un défaut à 30 s (`infra/modules/observability/variables.tf:22-26`). La couche ne le reçoit pas du contrat app (`infra/envs/dev/observability/main.tf:24-35`), et le timeout réel vient d'un autre défaut (`infra/modules/rag-api/variables.tf:38-41`).
  - Des limites applicatives sont codées en dur dans la couche dev : `infra/envs/dev/app/main.tf:77-79`.
- **Impact :** changer le timeout de la Lambda rendrait l'alarme p95 fausse sans erreur visible. La future prod devra recopier ces valeurs (risque d'écart dev/prod).
- **Recommandation :** publier `timeout` dans le contrat `/rag/<env>/api/*` et le lire dans observability ; passer les limites en variables de couche (tfvars par environnement). Renvoi aux piliers Terraform (08) et Modularité.

### [INFO] OPS-F8 — Pas de SLO formalisé ; alerte sur un seul canal e-mail
- **Preuves :**
  - L'unique abonnement est un e-mail : `infra/modules/observability/main.tf:43-47`.
  - Aucun SLO, SLI ni budget d'erreur dans `docs/` (recherche sans résultat).
  - La convention d'étiquette `Owner` annoncée (`docs/roadmap-production.md:70`) n'est pas appliquée (`infra/envs/dev/app/providers.tf:4-12`).
- **Impact :** acceptable pour une démo à un seul exploitant. Les seuils (1 erreur en 5 min) ne sont pas reliés à un objectif explicite, et la doc est en écart avec le code sur `Owner`.
- **Recommandation :** énoncer un SLO simple (par exemple 99 % de réponses non-5xx sur 30 jours, p95 < 10 s) et caler les seuils dessus ; aligner la roadmap (`Repository` tient lieu d'`Owner`) ou ajouter l'étiquette.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| OPS-01 | Infrastructure et opérations décrites en code (pas de dérive manuelle) | Met | `infra/` (8 modules, 6 couches) ; `scripts/apply-layer.sh:20-37` ; `scripts/push-image.sh:11-26` ; `scripts/invalidate-web.sh:10-15` ; import tracé `infra/envs/dev/edge/imports.tf:1-7` ; éléments hors Terraform scriptés ou documentés (`infra/envs/dev/observability/main.tf:14-17`, `infra/envs/dev/app/main.tf:36-43`) |
| OPS-02 | Pipeline CI/CD avec construction, tests et déploiement automatisés | Partial | `.github/workflows/deploy-dev.yml:28-133` ; `.github/workflows/pull-request.yml:24-118` ; écart : observability/shared/bootstrap hors pipeline (`deploy-dev.yml:6`, `docs/adr/0059-…:30`) → OPS-F3 |
| OPS-03 | Déploiements petits et réversibles ; stratégie de retour arrière définie | Partial | retour arrière = commit (`docs/adr/0058-…:16`, `infra/envs/dev/app/terraform.tfvars:1`) ; pas d'alias, de version ni de bascule progressive (`infra/modules/rag-api/main.tf:96-138`) ; pas de retour arrière automatique (`docs/adr/0058-…:31`) → OPS-F2 ; https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html |
| OPS-04 | Journaux structurés et centralisés (identifiants de corrélation, pas de secrets) | Met | `infra/modules/rag-api/main.tf:9-15`, `:116-121` ; `src/rag_app/handler.py:56-59`, `:142-155` ; tiers en WARNING `handler.py:30-33` |
| OPS-05 | Métriques des signaux d'or (latence, trafic, erreurs, saturation) | Met | latence p50/p95 `infra/modules/observability/main.tf:239-247` ; trafic `:151-165`, `:249-258` ; erreurs `:82-114` ; saturation (throttles) `:117-131` ; CloudFront et WAF `:260-279` |
| OPS-06 | Traçage distribué / corrélation des requêtes | Partial | traces LangFuse sans contenu `src/rag_app/tracing.py:42-68` ; `request_id` dans les journaux et réponses `handler.py:124` ; non relié aux traces, pas de X-Ray (`infra/modules/rag-api/main.tf:127`) → OPS-F5 |
| OPS-07 | Alarmes exploitables liées à des SLI ; chemin de notification défini | Partial | 6 alarmes + SNS e-mail `infra/modules/observability/main.tf:13-47`, `:82-206` ; pas de SLO, pas d'alarme sur le chemin public (`docs/adr/0053-…:35`) → OPS-F1, OPS-F8 ; https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/ops_workload_observability_create_alerts.html |
| OPS-08 | Runbooks / documentation d'exploitation (tâches courantes, incidents) | Partial | procédures dispersées `docs/adr/0054-…:19`, `:43` ; en-têtes d'usage des scripts `scripts/invalidate-web.sh:1-6` ; runbook à faire `docs/roadmap-production.md:155` → OPS-F4 |
| OPS-09 | Contrôles de santé (disponibilité, état prêt) | Partial | `GET /api/health` superficiel `src/rag_app/handler.py:128-129` ; utilisé à la main seulement `call_api.py:66-67` ; vie de l'exécution gérée par Lambda (serverless) → OPS-F1 |
| OPS-10 | Gestion de configuration et parité des environnements | Partial | configuration 12-factor `infra/envs/dev/app/main.tf:69-85` ; modules sans environnement (`infra/modules/rag-api/main.tf:1-2`) ; dev seul déployé (`infra/envs/` = `dev`), valeurs codées en dur et défauts dupliqués → OPS-F7 |
| OPS-11 | Tests automatisés comme porte de publication | Partial | 50 tests pytest + pre-commit dans les PR `.github/workflows/pull-request.yml:54-57`, `.pre-commit-config.yaml:44-51` ; garde-fou après déploiement `evaluate.py:207-229` ; protection de branche non vérifiable → OPS-F6 |
| OPS-12 | Retour d'expérience après incident (rétrospectives, budget d'erreur) | Partial | leçons consignées `APPRENTISSAGE.md:3811-3823`, `APPRENTISSAGE.md:4021-4024` ; ADR mis à jour `docs/adr/0054-…:21-23` ; pas de modèle post-mortem ni de budget d'erreur |
| OPS-13 | Étiquetage permettant d'attribuer la responsabilité opérationnelle | Met | `default_tags` Project/Environment/Component/ManagedBy/Repository dans chaque couche (`infra/envs/dev/app/providers.tf:4-12`, `infra/bootstrap/providers.tf:7-11`) ; `Owner` absent (Info, OPS-F8) |
| OPS-14 | Tableaux de bord de visibilité opérationnelle | Met | `infra/modules/observability/main.tf:213-291` (7 widgets : métier, coût, latence, Lambda, CloudFront, WAF, dernières erreurs) |

Calcul : (1,5 + 0,75 + 0,5 + 1,5 + 1 + 0,5 + 0,5 + 0,5 + 0,5 + 0,5 + 0,5 + 0,25 + 0,5 + 0,5) / 14 = 9,5 / 14 = **67,9 → 68**.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Sonder le parcours public (alarme CloudFront `5xxErrorRate` + sonde planifiée sur `/api/health` par CloudFront) et vérifier par CloudFront après déploiement (OPS-F1) | S |
| P1 | Workflow planifié de détection de dérive (plan des 5 couches, rôle lecture seule) ; observability dans le pipeline derrière une approbation (OPS-F3) | S |
| P1 | Avant la prod : versions et alias `live` sur la Lambda, évaluation de la nouvelle version avant bascule, retour arrière par alias (OPS-F2) | M |
| P2 | Runbook `docs/exploitation.md` (une section par alarme + procédures), lien dans chaque `alarm_description` (OPS-F4) | S |
| P2 | Ruleset GitHub codifié (contrôles obligatoires, pas de push direct) ou pytest en tête de `deploy-dev` (OPS-F6) | S |
| P3 | `request_id` dans les traces LangFuse et dans les messages d'erreur de la page (OPS-F5) | S |
| P3 | Publier `timeout` dans le contrat app ; limites applicatives en variables de couche (OPS-F7) | S |
| P3 | SLO simple et seuils alignés ; harmoniser la convention `Owner` (OPS-F8) | S |

## Notes et hypothèses

- Mode statique uniquement (live_aws = OFF) : l'existence réelle des alarmes, de l'abonnement SNS confirmé et du tableau de bord (OPS-04/05/07/14) n'est pas corroborée dans le compte. Les verdicts reposent sur le code Terraform et les ADR.
- La protection de branche GitHub et les règles des environnements GitHub (`dev`) ne sont pas visibles dans le dépôt : non vérifiées, d'où le Partial d'OPS-11.
- Fichiers lus en détail : les workflows, `scripts/*.sh`, `infra/modules/{observability,rag-api}`, les couches `envs/dev/{app,observability}`, `src/rag_app/{handler,tracing}.py`, `evaluate.py`, `call_api.py`, les ADR 0053, 0054 et 0058, la roadmap et des extraits d'`APPRENTISSAGE.md` (§44, §46, §48). Les autres modules ont été échantillonnés (budget-guard, container-registry, frontend, `edge/imports.tf`, `providers.tf`).
- Contexte pris en compte : démo publique, budget < 30 €/mois, exploitant unique, dev seul déployé. Les risques acceptés (pas de retour arrière automatique en dev, CloudFront et WAF au tableau de bord seulement, observability manuelle) restent des constats, avec une sévérité tempérée (Medium au plus).
- La suspension de Bedrock (depuis le 2026-10-19) rend le garde-fou rouge : c'est le comportement attendu, pas un défaut du pipeline.
- Renvois : le multi-AZ et le RTO/RPO relèvent de la Fiabilité (03) ; la duplication entre couches (OPS-F7) relève de Terraform (08) et de la Modularité, sans double comptage ; la journalisation WAF et CloudFront désactivée (CKV2_AWS_31, CKV_AWS_86) relève de la Sécurité.
- Documentation AWS consultée par le serveur MCP AWS (`search_documentation`), URL citées plus haut.
