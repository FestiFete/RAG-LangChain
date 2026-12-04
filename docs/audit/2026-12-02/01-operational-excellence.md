# Excellence opérationnelle — Audit

**Score :** 84/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** high
**Applicable :** oui
**Score précédent (2026-10-23) :** 71/100 → **actuel :** 84/100

## Charte et périmètre

Ce pilier évalue la capacité à exploiter, surveiller et améliorer en continu la charge de travail : opérations sous forme de code, CI/CD et sûreté des mises en production, journaux, métriques, traces, alarmes, procédures d'exploitation, contrôles de santé, parité des environnements, tests comme portes de publication, retour d'expérience, étiquetage et tableaux de bord.

Ré-audit différentiel au commit `3e78d33` (worktree `docs/e3-documentation`, `develop` + documentation E3), après la reconstruction A → E (ADR-0089 à ADR-0101, `docs/roadmap-reconstruction.md`). Dev et prod sont en service sur AgentCore depuis le 2026-12-01 ; l'ancienne Lambda d'agent et LangFuse sont retirés (ADR-0089).

Hors périmètre (renvois) : la capacité à faire évoluer le code relève de la **Maintenabilité (12)** ; la tolérance aux pannes, le RTO/RPO et le multi-AZ relèvent de la **Fiabilité (03)** ; la structure de l'IaC relève de **Terraform (08)** ; la protection de branche comme contrôle d'accès, `simulate_iam.py` hors CI et la journalisation CloudTrail relèvent de la **Sécurité (02)**. Les scripts du laboratoire (V1-V4) restent exclus, sauf `evaluate.py` et `call_api.py`.

Ancrage dans la documentation AWS (serveur MCP de documentation AWS consulté pour ce ré-audit) :
- principes de conception du pilier : https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/welcome.html
- OPS08-BP04, créer des alertes exploitables (anti-modèle : « too many non-critical alerts, leading to alert fatigue ») : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_workload_observability_create_alerts.html
- OPS06-BP04, automatiser les tests et le retour arrière : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html
- OPS10-BP02 (« chaque alerte doit avoir un runbook ou un playbook associé ») : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/ops_operations_health_ops_outcome_alerts.html
- Suppression des actions d'alarme composite (maintenance, déploiements) : https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarm-suppression.html
- Sondes CloudWatch Synthetics : https://repost.aws/knowledge-center/cloudwatch-synthetics-performance
- Versions et endpoints d'AgentCore Runtime (cité par ADR-0098) : https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| OPS-F1 | Medium | Une panne en amont du BFF (CloudFront, OAC, WAF, page) ne déclenche aucune alerte | Toujours ouvert | Toutes les alarmes sont en eu-west-3 sur le BFF, AgentCore ou les journaux (`infra/modules/observability/main.tf:86-436`) ; CloudFront et WAF au tableau de bord seulement (`:492-511`) ; `cloudwatch describe-alarms --region us-east-1` : aucune alarme ; `synthetics describe-canaries` (eu-west-3, us-east-1) : aucune sonde ; `/api/health` superficiel (`src/rag_bff/handler.py:127-128`) ; aucun `schedule` dans `.github/workflows/` |
| OPS-F2 | Medium → Low | Le chemin servi bascule dès l'application, sans évaluation avant mise en service | Partiellement corrigé | Corrigé pour l'agent : « live » figé, candidat `DEFAULT` évalué, bascule si vert (`.github/workflows/deploy-dev.yml:154-159`, `:171-241`) ; prod : contrôle après bascule et retour arrière automatique (`.github/workflows/deploy-prod.yml:137-152`). Reste : l'alias `live` du BFF suit la dernière version (`infra/modules/bff/main.tf:159-163` ; `lambda list-aliases` : `rag-dev-bff` live = 6 = dernière version) ; le retour arrière de prod ne couvre que l'agent (`deploy-prod.yml:148-152`) |
| OPS-F3 | Medium → Low | Couches appliquées hors pipeline et aucune détection de dérive planifiée | Partiellement corrigé | Les 7 couches de chaque environnement sont appliquées par la CI (`deploy-dev.yml:148-169`, `deploy-prod.yml:98-134`). Reste : `account`, `shared`, `bootstrap` manuels (`deploy-dev.yml:11-12`, `deploy-prod.yml:13-14`) ; application et retour arrière manuels documentés (`docs/exploitation.md:27`, `:48`) ; aucun workflow planifié |
| OPS-F4 | Medium → Low | Pas de runbook consolidé ; les alarmes ne renvoient à aucune procédure | Partiellement corrigé | `docs/exploitation.md` (138 lignes) : déploiement, release, retour arrière, portes de qualité, Logs Insights, table des alarmes avec réaction (`:108-121`), coupe-circuit, reconstruction. Reste : aucune `alarm_description` ne renvoie au guide (`infra/modules/observability/main.tf:94`, `:111`, `:129`, `:292`, `:404`…) ; le tableau de bord `rag-<env>` n'est pas cité dans le guide |
| OPS-F5 | Low | Corrélation incomplète côté visiteur et dans la Gateway | Toujours ouvert | La page n'affiche toujours pas le `request_id` (`web/app.js:189`) ; Lambda d'outils en `PassThrough` (`lambda get-function-configuration rag-{dev,prod}-tools` : `TracingConfig.Mode = PassThrough`) ; aucune livraison de journaux ou de traces de la Gateway (`logs describe-deliveries` : vide) ; `docs/adr/0085-agentcore-observability.md:85` |
| OPS-F6 | Low → Medium | Le déploiement ne réexécute pas les tests ; aucune protection de branche | Toujours ouvert (contexte changé) | Aucun pytest dans `deploy-dev.yml` ni `deploy-prod.yml` ; le dépôt est désormais **public** (`gh repo view` : `PUBLIC`), la protection de branche est donc gratuite, mais `develop` et `main` ne sont pas protégées (`gh api …/branches/{develop,main}/protection` : 404 « Branch not protected » ; `…/rulesets` : `[]`). La justification d'`docs/adr/0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md:9` (dépôt privé) ne tient plus |
| OPS-F7 | Low | Paramètres d'exploitation dupliqués entre couches | Partiellement corrigé | Corrigé : `RAG_MAX_*` en un seul endroit (`infra/layers/agent/main.tf:135-139`, couche `app` retirée). Reste : seuil p95 dérivé d'un défaut de 30 s (`infra/modules/observability/variables.tf:28-32`) non relié au délai du BFF (`infra/modules/bff/variables.tf:34-37`, `infra/layers/observability/main.tf:57-68`) ; « p95 > 20 s » recopié dans `docs/exploitation.md:115` |
| OPS-F8 | Info | Pas de SLO formalisé ; alerte sur un seul canal e-mail ; étiquette `Owner` absente | Toujours ouvert | Un abonnement e-mail par sujet, confirmé (`sns list-subscriptions-by-topic rag-{dev,prod}-alerts`) ; aucun SLO dans `docs/` ; `infra/envs/prod/bff/providers.tf:4-10` sans `Owner` |
| OPS-F9 | Low | `deploy-dev` vise l'ancienne architecture | Corrigé | `deploy-dev.yml:1-9`, `:148-169` (couches AgentCore), `:171-241` (candidat évalué) ; `scripts/lambda-release.sh` supprimé ; AgentCore Evaluations en CI (`deploy-prod.yml:72-75`) ; exécutions vertes `deploy-dev` du 2026-12-02 et `deploy-prod` du 2026-12-01 (`gh run list`) |
| OPS-F10 | Low | Surveillance centrée sur le BFF : rien sur le Runtime, la Gateway, Cedar ni la Lambda d'outils | Partiellement corrigé | Corrigé : 5 alarmes AgentCore (Runtime, Gateway, mémoire, Cedar, sessions) (`infra/modules/observability/main.tf:273-436`, ADR-0095), 14 alarmes par environnement en service (`contexte/aws/alarmes.json`) ; causes du BFF distinguées (`runtime`, `paused`, `timeout`) (`src/rag_bff/handler.py:156-170`). Reste : aucune alarme sur `rag-<env>-tools` ; tableau de bord sans widget AgentCore ni outils (`main.tf:445-522`) ; enveloppe 503 de l'agent toujours `reason: "agent"` (`handler.py:190`) |
| OPS-F11 | Medium | L'alarme `cedar-deny` sonne à chaque déploiement et à chaque mesure : le signal « injection réussie » est noyé | Nouveau | `cloudwatch describe-alarm-history` (depuis le 2026-11-30) : 10 passages en ALARM de `rag-dev-cedar-deny`, 3 de `rag-prod-cedar-deny` ; comportement assumé (`docs/adr/0095-alarmes-agentcore.md:45`, `docs/exploitation.md:118`) ; jeu adversarial rejoué à chaque déploiement (`deploy-dev.yml:197-202`, `deploy-prod.yml:147`) |

Bilan : 1 corrigé (OPS-F9), 5 partiellement corrigés (OPS-F2, OPS-F3, OPS-F4, OPS-F7, OPS-F10), 4 toujours ouverts (OPS-F1, OPS-F5, OPS-F6, OPS-F8), 0 sans objet ; 1 nouveau (OPS-F11).

### Ce que la reconstruction apporte au pilier

- **Gagné** : la chaîne servie a de nouveau un pipeline de bout en bout, en dev (image, 7 couches, candidat évalué avant bascule) comme en prod (image identique à la dev, AgentCore Evaluations, contrôle, retour arrière automatique) ; le guide d'exploitation existe ; les services AgentCore sont sous alarme ; dev et prod ont les mêmes 7 racines ; abonnements SNS confirmés ; alarmes vérifiées en conditions réelles (coupe-circuit, ADR-0100).
- **Pas encore rendu** : le chemin public en amont du BFF reste aveugle, le BFF n'a pas de retour arrière, la porte de tests repose toujours sur la discipline alors que la protection de branche est devenue gratuite, et l'alarme Cedar est devenue bruyante.

## Points forts

- **Un déploiement en dev évalue la nouvelle version de l'agent avant de la servir.** « live » est figé sur la version servie, le candidat est joint par `DEFAULT`, deux portes (référence et adversarial) tournent toutes deux, et « live » ne bascule que si les deux sont vertes ; sinon les visiteurs gardent la version précédente. _Preuves : `.github/workflows/deploy-dev.yml:133-159`, `:171-241`, `docs/adr/0098-ci-dev-agentcore-evaluation-du-candidat-avant-bascule.md:23-34`._
- **La prod ne promeut que l'image que la dev sert, à l'empreinte près, et revient en arrière seule.** Vérification de l'empreinte ECR contre la version « live » de dev, AgentCore Evaluations sur cette image, contrôle par le BFF de prod, retour arrière automatique de « live » si rouge, récapitulatif explicite. _Preuves : `.github/workflows/deploy-prod.yml:53-75`, `:137-179`, `docs/adr/0099-prod-agentcore-racines-et-promotion.md:31-38`._
- **Le pipeline fonctionne et ses échecs sont expliqués.** Le premier `deploy-prod` a échoué deux fois sans toucher les visiteurs ; chaque cause (nom Cedar unique dans le compte, échantillonnage des traces Lambda) a reçu une correction, dont une reprise ciblée dans le juge. _Preuves : `gh run list` (échec puis succès de `deploy-prod` le 2026-12-01), `APPRENTISSAGE.md:5526-5546`, `scripts/evaluate_agentcore.py:138-144`._
- **Un guide d'exploitation unique** : déployer, release, revenir en arrière par composant, portes de qualité avec seuils et coûts, requêtes Logs Insights prêtes à l'emploi, réaction par alarme, coupe-circuit, reconstruction. _Preuves : `docs/exploitation.md:14-51`, `:73-121`, `:123-138`._
- **Les services AgentCore sont sous alarme, avec des dimensions vérifiées contre les séries réelles**, une alarme par signal (calcul de métriques `FILL`) pour limiter coût et e-mails. _Preuves : `infra/modules/observability/main.tf:273-436`, `docs/adr/0095-alarmes-agentcore.md:15-29`._
- **Les alarmes ont prouvé qu'elles sonnent.** Le test du coupe-circuit a fait passer `upstream-unavailable` et `guardrail-unavailable` en ALARM dans les deux environnements (2026-12-01 18:15-18:16) ; les abonnements e-mail sont confirmés. _Preuves : `cloudwatch describe-alarm-history`, `sns list-subscriptions-by-topic rag-{dev,prod}-alerts`, `docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md`._
- **Parité dev/prod réelle** : 7 racines identiques par environnement, mêmes modules de couche, identité des 17 couches vérifiée en pre-commit, plans de PR sur 16 couches. _Preuves : `contexte/terraform-dirs.txt`, `.pre-commit-config.yaml:49-51`, `.github/workflows/pull-request.yml:71`._
- **Boucle d'apprentissage entretenue** : chaque incident de la reconstruction est consigné avec ses pièges et sa règle (ordre de Budgets, échantillonnage, unicité Cedar). _Preuves : `APPRENTISSAGE.md:5455-5480`, `:5526-5546`, `:5575-5581`._

## Faiblesses / constats

### [MEDIUM] OPS-F1 — Une panne en amont du BFF (CloudFront, OAC, WAF, page) ne déclenche aucune alerte — _toujours ouvert_
- **Preuves :**
  - Les 14 alarmes de chaque environnement portent sur le BFF, AgentCore ou les journaux, toutes en `treat_missing_data = "notBreaching"` : `infra/modules/observability/main.tf:86-436`.
  - CloudFront (`5xxErrorRate`) et WAF ne sont qu'au tableau de bord : `infra/modules/observability/main.tf:492-511`.
  - `cloudwatch describe-alarms --region us-east-1` : aucune alarme ; `synthetics describe-canaries` (eu-west-3 et us-east-1) : aucune sonde.
  - `GET /api/health` répond `ok` sans rien vérifier, et rien ne le sonde : `src/rag_bff/handler.py:127-128` ; aucun `schedule` dans `.github/workflows/`.
- **Impact :** les deux environnements sont maintenant **publics et en service**. Si CloudFront, l'OAC, le WAF (règle trop stricte) ou la page tombent, aucune requête n'atteint le BFF : les alarmes restent à OK, et le seul signal est un visiteur qui écrit. Écart à OPS08-BP04.
- **Recommandation :**
  - alarme CloudFront `5xxErrorRate` (fournisseur `us-east-1`) par distribution, vers un sujet SNS en us-east-1 (ou le sujet existant si l'on accepte une alarme interrégion via EventBridge) ;
  - sonde planifiée de la page et de `GET /api/health` par l'adresse CloudFront ;
  - à terme, `GET /api/health?deep` qui vérifie la joignabilité du Runtime (`/ping`) sans appeler le modèle.
- **Solution alternative :** sonde CloudWatch Synthetics « heartbeat » (environ 0,9 $/mois à une exécution par heure, alarme native sur `SuccessPercent`) ; ou workflow GitHub planifié gratuit qui interroge les deux URL et échoue (e-mail GitHub) en cas d'écart. Pour : coût nul, déjà dans l'outillage ; contre : notification hors SNS, granularité horaire. Effort S. Impact : fiabilité +, coût négligeable.

### [MEDIUM] OPS-F6 — Les déploiements ne réexécutent pas les tests, et aucune branche n'est protégée alors que c'est devenu gratuit — _toujours ouvert (contexte changé)_
- **Preuves :**
  - Aucun pytest ni pre-commit dans `.github/workflows/deploy-dev.yml` (déclenché par tout push sur `develop`, `:18-22`) ni dans `.github/workflows/deploy-prod.yml` (lancé à la main sur `main`, `:17-18`, `:36`).
  - Le dépôt est **public** (`gh repo view` : `PUBLIC`). `gh api repos/…/branches/develop/protection` et `…/branches/main/protection` : 404 « Branch not protected » ; `gh api repos/…/rulesets` : `[]`.
  - L'ADR-0067 justifiait l'absence de protection par l'offre gratuite d'un dépôt **privé** : `docs/adr/0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md:9`, `:34`. Ce n'est plus le cas.
  - Le hook des agents de code ne bloque que la réécriture forcée de `develop`/`main` : `.claude/hooks/guard_bash.py:32-33`.
- **Impact :** un push direct ou une fusion avec une CI rouge sur `develop` applique en dev le BFF, les outils, la Gateway et la page sans aucun test ; seule la nouvelle version du Runtime est filtrée par l'évaluation. Côté prod, un push direct sur `main` suivi d'une release déploierait le BFF sans tests ; le contrôle d'après bascule le verrait, mais ne reviendrait en arrière que sur l'agent (OPS-F2). La porte existe (239 tests en PR) mais reste contournable, alors que la fermer ne coûte plus rien.
- **Recommandation :** un ruleset sur `develop` et `main` : PR obligatoire, statuts requis « Contrôles (pre-commit) » et les plans, pas de push forcé ni de suppression. Le décrire dans un ADR qui remplace la conséquence d'ADR-0067:34. Effort S.
- **Solution alternative :** job `tests` (pytest + pre-commit) en tête de `deploy-dev` et `deploy-prod`, avec `needs:`. Pour : indépendant de la configuration GitHub, versionné dans le dépôt ; contre : quelques minutes de plus par déploiement, et n'empêche pas l'arrivée du commit sur la branche. Les deux se combinent. Effort S. Impact : sécurité + (renvoi Sécurité pour le volet contrôle d'accès), fiabilité +.

### [MEDIUM] OPS-F11 — L'alarme `cedar-deny` sonne à chaque déploiement et à chaque mesure : le signal « injection réussie » est noyé — _nouveau_
- **Preuves :**
  - `cloudwatch describe-alarm-history --history-item-type StateUpdate` depuis le 2026-11-30 : `rag-dev-cedar-deny` passe en ALARM 10 fois (dont 2026-12-02 12:19 et 14:39, heures des `deploy-dev`), `rag-prod-cedar-deny` 3 fois (2026-12-01 17:54 et 23:56, après les `deploy-prod` ; 2026-12-02 18:00, sans `deploy-prod` ce jour-là).
  - Le comportement est assumé : « Les tests de refus Cedar (C2, jeu adversarial) déclencheront l'alarme `cedar-deny` : c'est attendu » (`docs/adr/0095-alarmes-agentcore.md:45`) ; « injection de prompt réussie, ou un test » (`docs/exploitation.md:118`).
  - Le jeu adversarial tourne à chaque déploiement en dev (`.github/workflows/deploy-dev.yml:197-202`) et à chaque release en prod (`.github/workflows/deploy-prod.yml:147`) ; seuil `> 0` sur 5 min (`infra/modules/observability/main.tf:400-416`).
  - Même motif, moins marqué, pour `prompt-attacks` et `agentcore-sessions-high` en dev (passages en ALARM du 2026-12-01).
- **Impact :** l'alarme la plus significative pour la sécurité de l'agent (un outil interdit tenté par le modèle) est la plus bruyante. L'exploitant apprend à ignorer l'e-mail ; le passage en ALARM de la prod du 2026-12-02 18:00 ne peut pas être distingué d'une vraie injection sans enquête (vraisemblablement les mesures de la journée, rien ne le prouve dans les alarmes). C'est l'anti-modèle « alert fatigue » d'OPS08-BP04.
- **Recommandation :**
  - fenêtre de déploiement explicite : une alarme « déploiement en cours » (métrique publiée par la CI au début et à la fin, ou état d'une alarme pilotée) utilisée comme **suppresseur** d'une alarme composite qui porte la notification de `cedar-deny` et `prompt-attacks` ;
  - documenter dans `docs/exploitation.md` comment rapprocher un passage en ALARM d'une exécution CI (heure, `gh run list`) et des sessions `adv-*` des journaux du BFF ;
  - en prod, garder dans le contrôle d'après bascule les cas adversariaux qui ne sollicitent pas Cedar, et réserver les autres à la dev.
- **Solution alternative :** alarme sur un filtre de métrique des journaux du Runtime qui exclut les sessions de test (préfixe `adv-`/`eval-`), à la place de la métrique `DenyDecisions` du moteur. Pour : seules les vraies sessions alertent, sans dépendre de la CI ; contre : dépend du journal de l'agent et d'une convention de nommage, et ne voit pas un refus que l'agent n'aurait pas journalisé. Effort S à M. Impact : sécurité + (signal fiable), coût neutre (une alarme composite).

### [LOW] OPS-F2 — Le BFF bascule dès l'application et n'a pas de retour arrière automatique — _partiellement corrigé_
- **Preuves :**
  - **Corrigé** pour l'agent : candidat évalué avant bascule en dev (`.github/workflows/deploy-dev.yml:154-159`, `:223-241`), contrôle puis retour arrière automatique en prod (`.github/workflows/deploy-prod.yml:137-152`).
  - **Reste** : l'alias `live` du BFF suit la dernière version publiée (`infra/modules/bff/main.tf:159-163` ; constaté : `rag-dev-bff` alias `live` = version 6 = dernière version, `lambda list-aliases` et `list-versions-by-function`). Le guide l'admet (`docs/exploitation.md:50`).
  - Le retour arrière de `deploy-prod` ne repointe que « live » de l'agent (`deploy-prod.yml:148-152`) : un BFF, des outils ou une Gateway fautifs restent servis après un contrôle rouge.
  - En prod, la nouvelle version de l'agent est servie environ 5 minutes avant le contrôle : choix assumé (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:56`), pas compté comme défaut.
- **Impact :** les changements du BFF (filtre d'attaques, enveloppe, délais) sont les plus fréquents hors agent ; leur retour arrière passe par `git revert`, une PR et une release (dizaines de minutes).
- **Recommandation :** reprendre pour le BFF le modèle de l'agent : `ignore_changes` sur `function_version` de l'alias, version relevée avant l'application, alias déplacé après le contrôle et ramené si rouge (`aws lambda update-alias` dans le workflow). Effort S.

### [LOW] OPS-F3 — `account` et `shared` restent manuels, et aucune détection de dérive n'est planifiée — _partiellement corrigé_
- **Preuves :**
  - Corrigé : les 7 couches de chaque environnement sont appliquées par la CI (`.github/workflows/deploy-dev.yml:148-169`, `.github/workflows/deploy-prod.yml:98-134`).
  - Reste : `account`, `shared` et `bootstrap` manuels par décision (`deploy-dev.yml:11-12`, `deploy-prod.yml:13-14`) ; application et retour arrière à la main documentés (`docs/exploitation.md:27`, `:48`) ; aucun workflow planifié ; `scripts/env.sh status` existe mais n'est lancé que sur demande (`scripts/env.sh:4`, `:122-124`).
- **Impact :** une dérive (geste en console, application locale avec une variable de circonstance, retour arrière par `-var endpoint_version` oublié) n'est vue qu'à la PR suivante. Le cas d'`account` est le plus sensible : c'est elle qui porte le budget et le coupe-circuit.
- **Recommandation :** workflow `drift` planifié (quotidien) qui reprend la matrice des 16 plans de `pull-request.yml:71` avec le rôle de lecture seule, la règle « couche absente » (code 3) incluse, et échoue sur le code 2. Coût nul, effort S.

### [LOW] OPS-F4 — Le guide existe, mais les alarmes n'y renvoient pas — _partiellement corrigé_
- **Preuves :**
  - Corrigé : `docs/exploitation.md` couvre déploiement, release, retour arrière, portes, observation et une réaction par alarme (`:108-121`).
  - Reste : aucune `alarm_description` ne contient de lien vers le guide (`infra/modules/observability/main.tf:94`, `:111`, `:129`, `:147`, `:166`, `:184`, `:201`, `:218`, `:235`, `:292`, `:338`, `:360`, `:404`, `:424`) ; certaines réactions restent vagues (« santé du service, quotas », `docs/exploitation.md:116`) ; le tableau de bord `rag-<env>` n'est pas cité.
- **Impact :** l'e-mail d'alarme ne dit pas où chercher ; il faut connaître l'existence du guide. Écart résiduel à OPS10-BP02.
- **Recommandation :** suffixer chaque `alarm_description` par « Procédure : docs/exploitation.md#alarmes » (URL GitHub du dépôt public) ; ajouter le lien du tableau de bord et une ligne « premier geste » par alarme AgentCore. Effort S.

### [LOW] OPS-F5 — Corrélation encore incomplète côté visiteur, Gateway et outils — _toujours ouvert_
- **Preuves :**
  - La page n'affiche pas le `request_id` d'une erreur (`web/app.js:189`), bien que le BFF le renvoie (`src/rag_bff/handler.py:76-77`).
  - Lambda d'outils sans traçage actif : `lambda get-function-configuration rag-{dev,prod}-tools` → `TracingConfig.Mode = PassThrough` (le module ne déclare pas de `tracing_config`, `infra/modules/rag-tools/main.tf:102-125`).
  - Aucune livraison de journaux ou de traces de la Gateway : `logs describe-delivery-sources` et `describe-deliveries` vides ; limite reconnue (`docs/adr/0085-agentcore-observability.md:85`).
- **Impact :** un visiteur ne peut citer aucun identifiant ; une erreur ou un refus dans la Gateway ou la Lambda d'outils n'apparaît que comme un appel HTTP opaque dans la trace.
- **Recommandation :** afficher le `request_id` dans le message d'erreur ; `tracing_config { mode = "Active" }` sur la Lambda d'outils ; livraison « vended » des traces de la Gateway vers X-Ray. Effort S.

### [LOW] OPS-F10 — Lambda d'outils sans alarme, tableau de bord sans AgentCore — _partiellement corrigé_
- **Preuves :**
  - Corrigé : alarmes Runtime, Gateway, mémoire, Cedar et sessions (`infra/modules/observability/main.tf:273-436`) ; causes du BFF distinguées (`src/rag_bff/handler.py:156-170`).
  - Reste : aucune alarme sur `rag-<env>-tools` (les dimensions Lambda ne visent que le BFF, `main.tf:86-89` ; liste des 28 alarmes, `contexte/aws/alarmes.json`), alors que sa concurrence réservée est faible (2 en dev, 4 en prod, `contexte/aws/lambda-concurrence.txt`) ; tableau de bord sans widget AgentCore ni outils (`main.tf:445-522`) ; un 503 renvoyé par l'agent reste `reason: "agent"` (`handler.py:190`).
- **Impact :** une limitation de la Lambda d'outils (plafond = BFF × `RAG_MAX_TOOL_CONCURRENCY`) dégrade les réponses sans alarme propre ; la lecture d'un incident AgentCore oblige à quitter le tableau de bord.
- **Recommandation :** alarmes `Errors` et `Throttles` sur la Lambda d'outils ; widgets `AWS/Bedrock-AgentCore` (sessions, erreurs, latence) au tableau de bord ; propager la cause de l'enveloppe (`retry_after`, outil, modèle) dans le champ `reason`. Effort S.

### [LOW] OPS-F7 — Seuil de latence relié au délai du BFF par coïncidence — _partiellement corrigé_
- **Preuves :**
  - Corrigé : `RAG_MAX_*` ne sont plus définis qu'une fois (`infra/layers/agent/main.tf:135-139`).
  - Reste : `function_timeout_seconds` vaut 30 par défaut (`infra/modules/observability/variables.tf:28-32`) et n'est pas renseigné par la couche (`infra/layers/observability/main.tf:57-68`) ; le délai réel du BFF vaut aussi 30 par défaut (`infra/modules/bff/variables.tf:34-37`) ; le guide recopie « p95 > 20 s » (`docs/exploitation.md:115`).
- **Impact :** changer le délai du BFF fausserait l'alarme p95 et le guide sans erreur.
- **Recommandation :** publier `timeout` dans le contrat `bff` et le lire dans `observability`. Renvoi Terraform (08) et Modularité.

### [INFO] OPS-F8 — Pas de SLO formalisé ; un seul canal e-mail ; `Owner` absent — _toujours ouvert_
- **Preuves :** un abonnement e-mail confirmé par sujet (`sns list-subscriptions-by-topic rag-{dev,prod}-alerts`, `infra/modules/observability/main.tf:43-47`) ; aucun SLO ni budget d'erreur dans `docs/` ; `default_tags` sans `Owner` (`infra/envs/prod/bff/providers.tf:4-10`).
- **Impact :** acceptable pour un seul exploitant et une démonstration ; un objectif de latence aiderait à calibrer l'alarme p95 (démarrage à froid du Runtime).
- **Recommandation :** SLO simple (part de non-5xx hors pause, p95 à chaud) dans `docs/exploitation.md`, seuils alignés ; ajouter `Owner` ou le retirer de la convention.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| OPS-01 | Infrastructure et opérations décrites en code (pas de dérive manuelle) | Met | 7 racines par environnement + `account`, `shared`, `bootstrap` en Terraform (`contexte/terraform-dirs.txt`) ; plan enregistré puis appliqué (`scripts/apply-layer.sh`) ; workflows versionnés (`.github/workflows/deploy-dev.yml:148-169`, `deploy-prod.yml:98-134`) ; résiduels hors code documentés (e-mail SSM `infra/layers/observability/main.tf:47-50`, variable `DEV_DEPLOY_ENABLED`, environnements GitHub) ; détection de dérive → OPS-F3 |
| OPS-02 | Pipeline CI/CD avec construction, tests et déploiement automatisés | Met | PR : pre-commit (pytest, ruff, checkov, tflint…) et 16 plans (`.github/workflows/pull-request.yml:54-57`, `:71`) ; dev : image ARM64, couches, évaluation, bascule (`deploy-dev.yml:56-241`) ; prod : promotion manuelle outillée (`deploy-prod.yml:33-179`) ; exécutions vertes (`gh run list`, 2026-12-01/02) |
| OPS-03 | Déploiements petits et réversibles ; stratégie de retour arrière définie | Partial | Agent : candidat évalué avant bascule en dev, retour arrière automatique en prod (`deploy-dev.yml:154-159`, `deploy-prod.yml:148-152`) ; table de retour arrière par composant (`docs/exploitation.md:44-51`) ; BFF : alias qui suit la dernière version, pas de retour arrière automatique (`infra/modules/bff/main.tf:159-163`) → OPS-F2 ; https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html |
| OPS-04 | Journaux structurés et centralisés (corrélation, pas de secrets) | Met | BFF JSON sans contenu, `request_id` + `runtime_request_id` (`src/rag_bff/handler.py:179-181`) ; `LogFormat = JSON` sur les 4 Lambda (`lambda get-function-configuration`) ; rétention fixée : Runtime 7 j (dev, contenu) / 14 j (prod), Lambda 14 j, `aws/spans` 7 j (`contexte/aws/journaux.json`) |
| OPS-05 | Métriques des signaux d'or (latence, trafic, erreurs, saturation) | Met | Latence p50/p95, questions, 500/503, limitations, sessions, erreurs et limitations AgentCore, coût estimé (`infra/modules/observability/main.tf:53-67`, `:198-230`, `:287-436`) ; outils non couverts → OPS-F10 |
| OPS-06 | Traçage distribué / corrélation des requêtes | Met | BFF en traçage actif (`lambda get-function-configuration rag-{dev,prod}-bff` : `Active`, `infra/modules/bff/main.tf:134-138`) ; ADOT de bout en bout (`docs/adr/0085-agentcore-observability.md:49`) ; destination X-Ray `CloudWatchLogs` active (`xray get-trace-segment-destination`) ; résiduel → OPS-F5 |
| OPS-07 | Alarmes exploitables liées à des SLI ; chemin de notification défini | Partial | 14 alarmes par environnement vers SNS, abonnements confirmés (`contexte/aws/alarmes.json`, `sns list-subscriptions-by-topic`) ; réaction par alarme (`docs/exploitation.md:108-121`) ; ni chemin public, ni SLO, alarme Cedar bruyante → OPS-F1, OPS-F8, OPS-F11 ; https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_workload_observability_create_alerts.html |
| OPS-08 | Runbooks / documentation d'exploitation | Met | `docs/exploitation.md:1-138` (déployer, release, retour arrière, vecteurs, portes, observer, alarmes, coûts, reconstruction) ; procédure de test du coupe-circuit (`docs/adr/0100-…`) ; liens depuis les alarmes absents → OPS-F4 |
| OPS-09 | Contrôles de santé (disponibilité, état prêt) | Partial | `/ping` du Runtime (`docs/adr/0079-contrat-http-du-runtime.md:13`) ; `/api/health` du BFF superficiel et non sondé (`src/rag_bff/handler.py:127-128`) ; aucune sonde (`synthetics describe-canaries` vide) → OPS-F1 |
| OPS-10 | Gestion de configuration et parité des environnements | Met | Mêmes 7 racines dev/prod sur les mêmes modules de couche (`contexte/terraform-dirs.txt`, `infra/envs/prod/observability/main.tf:5-11`) ; écarts voulus listés (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:20-27`) ; identité des couches vérifiée (`.pre-commit-config.yaml:49-51`) ; résiduel → OPS-F7 |
| OPS-11 | Tests automatisés comme porte de publication | Partial | 239 tests et pre-commit en PR (`.github/workflows/pull-request.yml:54-57`, `contexte/pytest.txt`) ; portes de qualité au déploiement (`deploy-dev.yml:191-221`, `deploy-prod.yml:72-75`, `:139-147`) ; branches non protégées, tests non rejoués au déploiement → OPS-F6 |
| OPS-12 | Retour d'expérience après incident | Partial | Incidents de la reconstruction consignés avec règle et correction (`APPRENTISSAGE.md:5455-5480`, `:5526-5546`), ADR-0100 ; pas de modèle de post-mortem ni de budget d'erreur (OPS-F8) |
| OPS-13 | Étiquetage pour la responsabilité opérationnelle | Met | `default_tags` Project/Environment/Component/ManagedBy/Repository (`infra/envs/prod/bff/providers.tf:4-10`) ; étiquettes de coût activées (ADR-0093) ; `Owner` absent (OPS-F8) |
| OPS-14 | Tableaux de bord de visibilité opérationnelle | Met | `infra/modules/observability/main.tf:445-522` ; tableaux `rag-dev` et `rag-prod` présents (`cloudwatch list-dashboards`) ; sans AgentCore → OPS-F10 |

Calcul : (1,5 + 1,5 + 0,5 + 1,5 + 1 + 1 + 0,5 + 1 + 0,5 + 1 + 0,5 + 0,25 + 0,5 + 0,5) / 14 = 11,75 / 14 = **83,9 → 84**. Évolutions de la grille : OPS-02 (pipeline AgentCore en service), OPS-08 (guide d'exploitation) et OPS-10 (prod sur les mêmes racines) passent de Partial à Met (+12,5 points).

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Ruleset sur `develop` et `main` (PR obligatoire, statuts requis) ; job `tests` en tête de `deploy-dev` et `deploy-prod` (OPS-F6) | S |
| P1 | Alarme CloudFront `5xxErrorRate` et sonde planifiée de la page et de `/api/health` par CloudFront (OPS-F1) | S |
| P1 | Supprimer les notifications de `cedar-deny` et `prompt-attacks` pendant les fenêtres de déploiement (alarme composite avec suppresseur), procédure de rapprochement CI ↔ alarme (OPS-F11) | S |
| P2 | Alias du BFF déplacé par la CI après contrôle, retour arrière du BFF dans `deploy-prod` (OPS-F2) | S |
| P2 | Workflow `drift` planifié : les 16 plans de la PR, rôle de lecture seule, échec sur le code 2 (OPS-F3) | S |
| P2 | Alarmes `Errors`/`Throttles` de la Lambda d'outils ; widgets AgentCore au tableau de bord (OPS-F10) | S |
| P3 | Lien vers `docs/exploitation.md` dans chaque `alarm_description` ; tableau de bord cité dans le guide (OPS-F4) | S |
| P3 | `request_id` affiché par la page ; traçage actif des outils ; traces de la Gateway (OPS-F5) | S |
| P3 | `timeout` du BFF publié dans le contrat et lu par `observability` (OPS-F7) | S |
| P3 | SLO simple, budget d'erreur ; convention `Owner` (OPS-F8) | S |

## Notes et hypothèses

- Mode statique + AWS en lecture seule (profil `rag-dev`, eu-west-3 ; us-east-1 pour CloudFront et Synthetics). Commandes utilisées : `cloudwatch describe-alarms`, `describe-alarm-history`, `list-dashboards`, `sns list-subscriptions-by-topic`, `synthetics describe-canaries`, `lambda get-function-configuration`, `list-aliases`, `list-versions-by-function`, `logs describe-delivery-sources`, `describe-deliveries`, `xray get-trace-segment-destination`, `bedrock-agentcore-control get-agent-runtime-endpoint`, `list-agent-runtime-versions`, `ssm get-parameter` (identifiants de Runtime, non secrets). Côté GitHub (lecture) : `gh repo view`, `gh api …/protection`, `…/rulesets`, `…/environments`, `gh run list`, `gh variable list`. Aucune valeur secrète lue ; l'adresse e-mail des alertes n'est pas reproduite.
- Le contenu du tableau de bord en service n'a pas été relu (seule sa présence est vérifiée) ; il est supposé conforme au code appliqué par la CI.
- Le passage en ALARM de `rag-prod-cedar-deny` du 2026-12-02 18:00 n'est rattaché à aucune exécution `deploy-prod` ; les mesures de qualité en prod du même jour (inventaire) en sont l'explication probable, non prouvée. C'est précisément l'ambiguïté que décrit OPS-F11.
- Contexte respecté, sans compter d'oubli : démo publique à un seul mainteneur, budget 20 $/mois, région unique, filtre d'attaques en détection, second appelant du Runtime en dev seulement (donc pas d'évaluation du candidat avant bascule en prod), `account`/`shared`/`bootstrap` manuels par décision, test d'intrusion hors périmètre.
- Renvois sans double comptage : multi-AZ et RTO/RPO → Fiabilité (03) ; duplication de valeurs (OPS-F7) → Terraform (08) et Modularité ; protection de branche comme contrôle d'accès, `simulate_iam.py` hors CI, CloudTrail → Sécurité (02) ; coût des évaluations par déploiement (≈ 0,15 $ en dev, ≈ 0,29 $ par release) → Coût.
- Analyseurs du paquet de contexte : checkov 470 réussis, 0 échec, 93 exceptions justifiées ; tflint, ruff et pip-audit sans constat ; 239 tests réussis. Rien de propre à ce pilier.
- Fichiers lus en détail : les 3 workflows ; `docs/exploitation.md` ; `infra/modules/observability/main.tf` et `variables.tf` ; `infra/layers/observability/main.tf` ; `src/rag_bff/handler.py` (erreurs, santé) ; `web/app.js` (erreurs) ; ADR 0090, 0095, 0098, 0099 ; `APPRENTISSAGE.md` §78-83. Échantillonnés : `infra/modules/bff/main.tf`, `infra/modules/agent-runtime/main.tf`, `infra/modules/rag-tools/main.tf`, `scripts/evaluate_agentcore.py`, `scripts/evaluate_adversarial.py`, `scripts/env.sh`, `.pre-commit-config.yaml`, `CLAUDE.md`, `.claude/hooks/guard_bash.py`.
