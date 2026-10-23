# Excellence opérationnelle — Audit

**Score :** 71/100  **Maturité :** 3 (Defined)  **Couverture :** 85 %  **Confiance :** medium
**Applicable :** oui
**Score précédent (2026-10-21) :** 68/100 → **actuel :** 71/100

## Charte et périmètre

Ce pilier évalue la capacité à exploiter, surveiller et améliorer en continu la charge de travail : opérations sous forme de code, CI/CD et sûreté des mises en production, journaux, métriques, traces, alarmes, procédures d'exploitation, contrôles de santé, parité des environnements, tests comme portes de publication, retour d'expérience, étiquetage et tableaux de bord.

Ré-audit différentiel au commit `3bddbf1` (develop, après P8.10). Il couvre ce que la migration vers AgentCore (ADR-0070 à ADR-0087, `docs/roadmap-agentcore.md`) change pour l'exploitation : chaîne servie BFF → Runtime → Gateway → outils, traces ADOT, évaluations par juges, sécurité des rôles et de la CI.

Hors périmètre (renvois) : la capacité à faire évoluer le code relève de la **Maintenabilité (12)** ; la tolérance aux pannes, le RTO/RPO et le multi-AZ relèvent de la **Fiabilité (03)** ; la structure de l'IaC relève de **Terraform (08)**. Les scripts du laboratoire (V1-V4) restent exclus, sauf `evaluate.py` et `call_api.py`.

Ancrage dans la documentation AWS (URL de l'audit précédent ; le serveur MCP de documentation AWS n'était pas disponible pour ce ré-audit) :
- principes de conception du pilier : https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/welcome.html
- OPS08-BP04, créer des alertes exploitables : https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/ops_workload_observability_create_alerts.html
- OPS06-BP04, automatiser les tests et le retour arrière : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html
- OPS09-BP06 / OPS10-BP02 (« chaque alerte doit avoir un runbook ou un playbook associé ») / OPS11-BP02 : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/ops_operations_health_ops_outcome_alerts.html
- Sondes CloudWatch Synthetics : https://repost.aws/knowledge-center/cloudwatch-synthetics-performance
- Alias Lambda (cité par ADR-0065) : https://docs.aws.amazon.com/lambda/latest/dg/configuration-aliases.html

## Différentiel avec le 2026-10-21

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| OPS-F1 | Medium | Une panne en amont de la fonction servie (CloudFront, OAC, WAF, page) ne déclenche aucune alerte | Toujours ouvert | Alarmes uniquement sur la fonction servie (le BFF) et les métriques de journaux, toutes en `notBreaching` : `infra/modules/observability/main.tf:84`, `:99`, `:115`, `:133`, `:152`, `:169`, `:186`, `:198` ; CloudFront et WAF au tableau de bord seulement : `:286-305` ; `/api/health` du BFF superficiel et non sondé : `src/rag_bff/handler.py:119-120` ; aucun déclencheur planifié : `.github/workflows/pull-request.yml:6-8`, `.github/workflows/deploy-dev.yml:11-15` |
| OPS-F2 | Medium | Mise en service à l'application, sans évaluation avant bascule, sur le chemin servi | Partiellement corrigé | Corrigé pour l'ancienne Lambda : versions, alias `live` et évaluation avant bascule (`docs/adr/0065-versions-lambda-et-alias-live-evaluation-avant-bascule.md:13-22`, `.github/workflows/deploy-prod.yml:70-84`). Le chemin servi aujourd'hui y échappe : alias du BFF qui suit la dernière version (`infra/modules/bff/main.tf:140-148`), endpoint `live` du Runtime qui suit la dernière version par défaut (`infra/modules/agent-runtime/main.tf:183-188`, constaté `docs/adr/0081-enveloppe-des-reponses-du-runtime.md:25`), évaluation AgentCore hors CI (`docs/adr/0086-agentcore-evaluations.md:73`) |
| OPS-F3 | Medium | Couches appliquées hors pipeline et aucune détection de dérive planifiée | Toujours ouvert (aggravé, en partie compensé) | 7 racines servies sont appliquées à la main (`account`, `shared`, `tools`, `gateway`, `agent`, `bff`, `observability`) : `docs/adr/0080-l-agent-sur-agentcore-runtime.md:19`, `docs/adr/0087-securite-des-roles-et-des-conversations.md:9`, `.github/workflows/deploy-dev.yml:122-129` ; aucun `schedule` ; amélioration : le plan de chaque PR couvre désormais 14 racines, `account` et `shared` compris (`.github/workflows/pull-request.yml:74`, `:91-106`) |
| OPS-F4 | Medium | Pas de runbook consolidé ; les alarmes ne renvoient à aucune procédure | Toujours ouvert | Descriptions d'alarmes sans lien : `infra/modules/observability/main.tf:90`, `:107`, `:125`, `:143`, `:160`, `:177`, `:194` ; pas de `docs/exploitation.md` (contenu de `docs/`) ; runbook reporté à P8.14 : `docs/roadmap-agentcore.md:119` |
| OPS-F5 | Low | Corrélation incomplète entre journaux, traces et visiteur | Partiellement corrigé | Trace bout en bout BFF → Runtime → Memory → Gateway → outil → modèle (`docs/adr/0085-agentcore-observability.md:32`, `:49`, `:77`) ; `request_id` et `runtime_request_id` dans la même ligne du BFF (`src/rag_bff/handler.py:158-160`). Reste : la page n'affiche pas le `request_id` (`web/app.js:119`, `:137`) ; Gateway et Lambda d'outils non tracées (`docs/adr/0085-agentcore-observability.md:85`) |
| OPS-F6 | Low | Le déploiement ne réexécute pas les tests ; porte reposant sur une protection de branche non codifiée | Toujours ouvert (contexte précisé) | Aucun pytest dans `.github/workflows/deploy-dev.yml:48-179` ni `.github/workflows/deploy-prod.yml:27-92` ; protection de branche **impossible** sur l'offre gratuite d'un dépôt privé : `docs/adr/0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md:9`, `:33-34` |
| OPS-F7 | Low | Paramètres d'exploitation dupliqués entre couches | Partiellement corrigé | Parité dev/prod par modules de couche (ADR-0063, `infra/envs/dev/observability/main.tf:5-13`). Reste : seuil de latence dérivé d'un défaut de 30 s (`infra/modules/observability/variables.tf:28-32`), non relié au délai du BFF (`infra/modules/bff/variables.tf:34-37`, `infra/layers/observability/main.tf:46-58`) ; limites applicatives codées en dur et désormais dupliquées : `infra/layers/app/main.tf:96-98`, `infra/layers/agent/main.tf:114-116` |
| OPS-F8 | Info | Pas de SLO formalisé ; alerte sur un seul canal e-mail ; étiquette `Owner` absente | Toujours ouvert | `infra/modules/observability/main.tf:43-47` ; aucun SLO dans `docs/` ; `infra/envs/dev/bff/providers.tf:4-12` sans `Owner` |
| OPS-F9 | Low | `deploy-dev` vise l'ancienne architecture : un lancement manuel recréerait l'ancienne Lambda et évaluerait un composant qui ne sert plus | Nouveau | `.github/workflows/deploy-dev.yml:15`, `:51`, `:123-129`, `:152-167` ; `call_api.py:28` ; `scripts/lambda-release.sh:17-18` |
| OPS-F10 | Low | Surveillance centrée sur le BFF : rien sur le Runtime, la Gateway, Cedar ni la Lambda d'outils | Nouveau | `infra/modules/observability/main.tf:84`, `:88-189` ; `infra/layers/observability/main.tf:7-25` ; `docs/adr/0081-enveloppe-des-reponses-du-runtime.md:40` ; `src/rag_bff/handler.py:168-169` |

Bilan : 0 corrigé, 3 partiellement corrigés (OPS-F2, OPS-F5, OPS-F7), 5 toujours ouverts (OPS-F1, OPS-F3, OPS-F4, OPS-F6, OPS-F8), 0 sans objet ; 2 nouveaux (OPS-F9, OPS-F10).

### Ce que la migration AgentCore apporte au pilier

- **Gagné** : traçage distribué de bout en bout (ADR-0085), réglé par environnement (contenu visible en dev, masqué hors dev) ; juges AgentCore avec garde-fou chiffré (ADR-0086) ; retour arrière du Runtime par une variable (`endpoint_version`, ADR-0080) ; contrat d'erreur explicite entre le Runtime et le BFF (ADR-0081) ; conservation des journaux du Runtime fixée en code (ADR-0085) ; vérification IAM outillée, `simulate_iam.py` 28/28 (ADR-0087) ; plans de PR sur 14 racines ; `env.sh` qui connaît les 8 couches.
- **Perdu ou pas encore rendu** : la chaîne servie n'a ni pipeline de déploiement ni évaluation avant bascule ; les nouveaux contrôles (juges, simulation IAM) ne tournent pas en CI ; les alarmes ne voient que l'entrée (le BFF). Le cadrage les place en P8.14 ; les risques qui restent d'ici là sont ci-dessous.

## Points forts

- **Toute la chaîne AgentCore est en Terraform, réglages de compte compris.** Transaction Search est dans la couche `account`. La conservation des journaux créés par AgentCore est fixée par un `terraform_data` idempotent. Le Runtime est versionné, avec un endpoint `live`. `env.sh` applique les 8 couches dans l'ordre des contrats, chacune par plan enregistré puis application de ce plan. _Preuves : `infra/modules/agent-runtime/main.tf:183-188`, `infra/modules/agent-runtime/main.tf:224-233`, `docs/adr/0085-agentcore-observability.md:20`, `scripts/env.sh:5-7`, `scripts/env.sh:153-159`, `scripts/apply-layer.sh:20-37`._
- **La mise en service par alias est en place pour la Lambda, et la prod ne bascule que si le garde-fou est vert** (correction d'OPS-F2 et de REL-F4, ADR-0065, ADR-0067). Le retour arrière prend quelques secondes. _Preuves : `.github/workflows/deploy-prod.yml:70-84`, `scripts/lambda-release.sh:7-10`, `docs/adr/0065-versions-lambda-et-alias-live-evaluation-avant-bascule.md:13-22`._
- **Une question se suit de bout en bout** (BFF, Runtime, mémoire, Gateway, outil, modèle). La cause d'un silence total (`Sampled=0` transmis par la Lambda) a été diagnostiquée puis corrigée par le traçage actif du BFF. Le contenu est masqué dans le conteneur hors dev. _Preuves : `docs/adr/0085-agentcore-observability.md:49`, `:56`, `infra/layers/agent/main.tf:57-72`, `infra/envs/dev/agent/terraform.tfvars:8`._
- **Journaux du BFF structurés et sans contenu**, avec les deux identifiants de requête (BFF et Runtime) ; mêmes événements que l'ancienne Lambda, donc filtres et alarmes réutilisés sans réécriture. _Preuves : `src/rag_bff/handler.py:155-172`, `docs/adr/0083-la-facade-publique-sur-agentcore.md:15`._
- **Un garde-fou de qualité sémantique existe et a été vérifié sans Bedrock** : trajectoire 100 %, exactitude ≥ 80 %, fidélité ≥ 80 %, refus ≥ 90 %, code de sortie 1 sinon. _Preuves : `scripts/evaluate_agentcore.py:55`, `:275`, `docs/adr/0086-agentcore-evaluations.md:32`, `:49`._
- **La CI tolère une infrastructure volontairement réduite sans masquer les vraies erreurs** (couche « absente » distinguée d'un échec), et l'interrupteur `DEV_DEPLOY_ENABLED` laisse une trace visible à chaque push. _Preuves : `.github/workflows/pull-request.yml:91-106`, `.github/workflows/deploy-dev.yml:32-46`, `docs/adr/0071-couche-absente-distinguee-d-une-erreur.md:16-21`._
- **La boucle d'apprentissage fonctionne** : chaque incident vécu devient un ADR avec son constat (recréation de dev par une fusion, script arrêté en silence par `set -e`, traces perdues par l'échantillonnage). _Preuves : `docs/adr/0073-interrupteur-du-deploiement-en-dev.md:11`, `docs/adr/0071-couche-absente-distinguee-d-une-erreur.md:12`, `docs/adr/0085-agentcore-observability.md:56`, `APPRENTISSAGE.md:5282`, `APPRENTISSAGE.md:5314`._

## Faiblesses / constats

### [MEDIUM] OPS-F1 — Une panne en amont de la fonction servie (CloudFront, OAC, WAF, page) ne déclenche aucune alerte — _toujours ouvert_
- **Preuves :**
  - Toutes les alarmes portent sur la fonction servie, devenue le BFF (`lambda_dims`, `infra/modules/observability/main.tf:84`), ou sur ses journaux. Elles sont en `treat_missing_data = "notBreaching"` : `:99`, `:115`, `:133`, `:152`, `:169`, `:186`, `:198`.
  - CloudFront et WAF n'apparaissent qu'au tableau de bord : `infra/modules/observability/main.tf:286-305`.
  - `GET /api/health` du BFF répond `ok` sans rien vérifier en aval, et rien ne le sonde : `src/rag_bff/handler.py:119-120` ; aucun workflow planifié (`.github/workflows/pull-request.yml:6-8`, `.github/workflows/deploy-dev.yml:11-15`).
- **Impact :** inchangé depuis le 2026-10-21. Si CloudFront, l'OAC (désormais vers le BFF), le WAF ou la page tombent, aucune invocation n'atteint le BFF : les alarmes restent à OK. La migration a ajouté des maillons (BFF, Runtime, Gateway), mais ils sont en aval : ce trou ne change pas. Écart à OPS08-BP04 et OPS06-BP04.
- **Recommandation :**
  - alarme CloudFront `5xxErrorRate` (fournisseur `us-east-1`) vers le sujet SNS ;
  - sonde planifiée du parcours public : `GET https://<distribution>/api/health` et la page ;
  - à terme, un `/api/health?deep` qui vérifie la joignabilité du Runtime sans appeler le modèle.
- **Solution alternative :** sonde CloudWatch Synthetics « heartbeat » (environ 0,9 $/mois à une exécution par heure), ou un workflow GitHub planifié gratuit qui interroge l'URL publique. Effort S.

### [MEDIUM] OPS-F2 — Le chemin servi (BFF, Runtime) bascule dès l'application, sans évaluation avant mise en service — _partiellement corrigé_
- **Preuves :**
  - **Corrigé** pour l'ancienne Lambda : `publish = true`, alias `live` que Terraform ne déplace pas, évaluation de la version candidate par son numéro, bascule en prod seulement si le garde-fou est vert (`docs/adr/0065-versions-lambda-et-alias-live-evaluation-avant-bascule.md:13-22`, `.github/workflows/deploy-prod.yml:70-84`, `.github/workflows/deploy-dev.yml:151-167`).
  - **Non repris** sur le chemin servi depuis P8.6c :
    - l'alias `live` du BFF suit la dernière version publiée (`function_version = aws_lambda_function.this.version`, `infra/modules/bff/main.tf:140-148`) ;
    - l'endpoint `live` du Runtime suit la dernière version tant que `endpoint_version` est nul (`infra/modules/agent-runtime/main.tf:183-188`). Constaté : un changement d'image a créé la version 2, et `live` l'a suivie dans la même application (`docs/adr/0081-enveloppe-des-reponses-du-runtime.md:25`).
  - Le retour arrière du Runtime passe par une variable (`endpoint_version`) et une nouvelle application de la couche `agent` : il n'existe pas d'équivalent de `lambda-release.sh rollback`, qui ne connaît que le contrat `api` (`scripts/lambda-release.sh:17-18`).
  - Le juge AgentCore (`--gate`) n'est branché sur aucune bascule (`docs/adr/0086-agentcore-evaluations.md:73`).
- **Impact :** en dev, le risque est faible : Bedrock est suspendu et l'application est manuelle. Mais les modules `agent-runtime` et `bff` sont ceux que P8.14 instanciera en prod. Leur défaut, « suivre la dernière version », y mettrait une image d'agent mauvaise devant 100 % du public dès l'`apply`. C'est le recul que l'ADR-0065 avait corrigé pour la Lambda.
- **Recommandation :** avant P8.14, garder pour l'agent la séquence de l'ADR-0065 :
  - `endpoint_version` obligatoire hors dev, donc pas de suivi par défaut ;
  - une nouvelle version créée par l'`apply` sans être servie, évaluée par `evaluate_agentcore.py --gate` à travers un qualificatif candidat, puis `endpoint_version` avancé seulement si le garde-fou est vert ;
  - un script `runtime-release.sh status|promote|rollback` qui reprend le rôle de `lambda-release.sh` ;
  - pour le BFF, le modèle de `rag-api` : alias déplacé par la CI, `ignore_changes`.
- **Solution alternative :** pas de canari pondéré géré pour AgentCore Runtime dans ce dépôt. Un second endpoint `candidate` (gratuit, le Runtime n'étant facturé qu'en session) appelé par le BFF sur un en-tête réservé au rôle d'évaluation ? Écarté : cela ouvrirait une surface publique. La variable épinglée, avec une évaluation hors du chemin public, reste préférable. Effort M. Impact : fiabilité +, sécurité neutre.

### [MEDIUM] OPS-F3 — Les couches de la chaîne servie sont appliquées à la main, sans détection de dérive planifiée — _toujours ouvert (aggravé, en partie compensé)_
- **Preuves :**
  - Le pipeline de déploiement n'applique que `data → app → edge` (`.github/workflows/deploy-dev.yml:122-129`), et il est suspendu (ADR-0073).
  - `account`, `shared`, `tools`, `gateway`, `agent`, `bff` et `observability` sont appliquées par l'administrateur : `docs/adr/0080-l-agent-sur-agentcore-runtime.md:19`, `docs/adr/0087-securite-des-roles-et-des-conversations.md:9`, `docs/adr/0085-agentcore-observability.md:19`.
  - La conservation des journaux du Runtime passe par un `local-exec` qui exige l'AWS CLI et des identifiants (`docs/adr/0085-agentcore-observability.md:82`).
  - Aucun workflow planifié.
  - Compensation : le plan de chaque PR couvre maintenant 14 racines, dont `account` et `shared` (`.github/workflows/pull-request.yml:74`), et `env.sh status` donne l'état de chaque couche (`scripts/env.sh:122`).
- **Impact :** le nombre de racines servies appliquées à la main passe de 3 à 7, avec l'identité administrateur du poste, sans trace dans GitHub. Une dérive (modification en console, `apply` local avec une variable de circonstance, comme l'incident du budget à 0,01 $ du 2026-10-21) n'est vue qu'à la PR suivante. Le contexte de migration explique l'application manuelle ; l'absence de détection planifiée, elle, ne dépend pas de la migration.
- **Recommandation :** workflow `drift` planifié (quotidien), qui reprend la matrice des 14 plans de `pull-request.yml` avec le rôle de lecture seule `github-rag-ci-plan`, la règle « couche absente » (code 3) incluse, et qui échoue sur le code 2. Coût nul, effort S. La réécriture de la CI (P8.14) pourra ensuite appliquer ces couches : la limite et le rôle de déploiement le permettent déjà (`docs/adr/0087-securite-des-roles-et-des-conversations.md:22-26`).
- **Solution alternative :** AWS Config (payant, redondant avec le plan Terraform). Le plan planifié reste la meilleure option.

### [MEDIUM] OPS-F4 — Pas de runbook consolidé ; les alarmes ne renvoient à aucune procédure — _toujours ouvert_
- **Preuves :**
  - Les `alarm_description` ne renvoient à aucune procédure : `infra/modules/observability/main.tf:90`, `:107`, `:125`, `:143`, `:160`, `:177`, `:194`.
  - `docs/` ne contient pas de document d'exploitation ; le runbook est reporté à P8.14 (`docs/roadmap-agentcore.md:119`).
  - Les procédures se sont multipliées, chacune dans son ADR :
    - suspendre ou reprendre dev (`docs/adr/0073-interrupteur-du-deploiement-en-dev.md:19-22`) ;
    - tout détruire ou tout reconstruire (`docs/adr/0069-destruction-integrale-et-reconstruction-depuis-zero.md:19-38`) ;
    - retour arrière du Runtime (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:18`) ;
    - test d'intrusion avec exception WAF temporaire (`docs/adr/0087-securite-des-roles-et-des-conversations.md:45-51`).
- **Impact :** l'exploitation d'AgentCore ajoute des gestes sans équivalent dans la console de la Lambda : épingler `endpoint_version`, régénérer la liste Cedar des articles, vérifier Transaction Search, confirmer l'abonnement SNS après `up`. Le jour d'une alerte, il faut retrouver la procédure parmi 87 ADR et plus de 5 000 lignes de journal. Écart à OPS10-BP02.
- **Recommandation :** écrire `docs/exploitation.md` dès maintenant, sans attendre P8.14 : une section par alarme (symptôme, requête Logs Insights sur le BFF puis le Runtime, actions, retour à la normale) et les procédures ci-dessus, et mettre le lien dans chaque `alarm_description`. Effort S.
- **Solution alternative :** des documents SSM Automation pour les remédiations sensibles à l'ordre (coupe-circuit). Effort M.

### [LOW] OPS-F5 — Corrélation encore incomplète côté visiteur et dans la Gateway — _partiellement corrigé_
- **Preuves :**
  - Corrigé :
    - X-Ray et ADOT de bout en bout (`docs/adr/0085-agentcore-observability.md:32`, `:49`) ;
    - LangFuse sorti du chemin servi ;
    - `request_id` du BFF et `runtime_request_id` journalisés ensemble (`src/rag_bff/handler.py:158-160`).
  - Reste :
    - la page n'affiche toujours pas le `request_id` en cas d'erreur (`web/app.js:119`, `:137`) ;
    - la Gateway (livraison vers X-Ray) et la Lambda d'outils (traçage actif) ne sont pas tracées : `docs/adr/0085-agentcore-observability.md:85`.
- **Impact :** un visiteur ne peut citer aucun identifiant. Un refus Cedar ou une erreur de la Lambda d'outils n'apparaît que comme l'appel HTTP vers la Gateway.
- **Recommandation :** afficher le `request_id` dans le message d'erreur de la page ; activer la livraison des traces de la Gateway et le traçage actif de la Lambda d'outils.

### [LOW] OPS-F6 — Les workflows de déploiement ne réexécutent pas les tests — _toujours ouvert (contexte précisé)_
- **Preuves :**
  - Aucun pytest dans `.github/workflows/deploy-dev.yml:48-179` ni dans `.github/workflows/deploy-prod.yml:27-92`.
  - La protection de branche est **indisponible** sur l'offre gratuite d'un dépôt privé : `docs/adr/0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md:9`. Un push direct sur `main` reste donc possible (`:33-34`).
- **Impact :** la recommandation « ruleset codifié » est hors de portée sans GitHub Pro. La porte repose donc sur la discipline ; `deploy-prod` lancé après un push direct déploierait du code non testé (le garde-fou qualité bloque toutefois la bascule).
- **Recommandation :** ajouter un job `tests` (pytest + pre-commit, ou `needs:` sur une réexécution) en tête de `deploy-prod`, et de la future CI AgentCore (P8.14). Effort S.

### [LOW] OPS-F7 — Paramètres d'exploitation encore dupliqués — _partiellement corrigé_
- **Preuves :**
  - Corrigé : la parité dev/prod est garantie par les modules de couche (ADR-0063), les racines ne portent que l'identité (`infra/envs/dev/observability/main.tf:5-13`).
  - Reste :
    - le seuil p95 dérive d'un défaut de 30 s (`infra/modules/observability/variables.tf:28-32`), que la couche ne renseigne pas (`infra/layers/observability/main.tf:46-58`). Le délai réel du BFF a aussi 30 s par défaut (`infra/modules/bff/variables.tf:34-37`) : la cohérence tient à une coïncidence ;
    - `RAG_MAX_*` sont codés en dur, maintenant en deux endroits : `infra/layers/app/main.tf:96-98` et `infra/layers/agent/main.tf:114-116`.
- **Impact :** changer le délai du BFF fausserait l'alarme p95 sans erreur ; les deux copies des limites peuvent diverger jusqu'au retrait de la couche `app`.
- **Recommandation :** publier `timeout` dans le contrat `bff` et le lire dans `observability` ; passer les limites en variables de la couche `agent`. Renvoi à Terraform (08) et à la Modularité.

### [LOW] OPS-F9 — `deploy-dev` vise l'ancienne architecture : un lancement manuel recréerait l'ancienne Lambda et évaluerait un composant qui ne sert plus — _nouveau_
- **Preuves :**
  - L'interrupteur ne coupe que les push : un `workflow_dispatch` passe toujours (`.github/workflows/deploy-dev.yml:15`, `:51` ; `docs/adr/0073-interrupteur-du-deploiement-en-dev.md:17`).
  - Le job applique `data → app → edge` (`.github/workflows/deploy-dev.yml:123-129`). La couche `app` recrée l'ancienne Lambda, que l'ADR-0083 demande de ne pas recréer (`docs/adr/0083-la-facade-publique-sur-agentcore.md:42`).
  - L'évaluation et la bascule visent le contrat `api` : `scripts/lambda-release.sh:17-18`, et `evaluate.py` sans `RAG_API_COMPONENT`, qui vaut `api` par défaut (`.github/workflows/deploy-dev.yml:152-167`, `call_api.py:28`).
  - Ni `evaluate_agentcore.py` ni `simulate_iam.py` ne tournent en CI : `docs/adr/0086-agentcore-evaluations.md:73`, `docs/adr/0087-securite-des-roles-et-des-conversations.md:83`.
- **Impact :** le retrait de l'ancienne Lambda et la réécriture de la CI sont prévus à P8.14, ce n'est pas un oubli. Le risque résiduel est un lancement manuel, par exemple « après le rétablissement de Bedrock », comme le suggère le commentaire de la ligne 15. Il recréerait une Lambda inutile (avec ses clés LangFuse) et donnerait un verdict vert ou rouge sur un composant qui ne sert pas le public : un faux signal de qualité.
- **Recommandation :** d'ici P8.14, soit appliquer l'interrupteur aussi au lancement manuel (avec une entrée `force` explicite), soit retirer le déclencheur manuel. Ajouter un workflow manuel « vérification AgentCore » (`simulate_iam.py`, `call_bff.py`, `evaluate_agentcore.py dev --gate`). Il exige un rôle qui ait `bedrock-agentcore:Evaluate` et la lecture des traces de dev, à séparer du rôle de plan (ADR-0087). Effort S.

### [LOW] OPS-F10 — Surveillance centrée sur le BFF : rien sur le Runtime, la Gateway, Cedar ni la Lambda d'outils — _nouveau_
- **Preuves :**
  - Les alarmes ne portent que sur la fonction servie (`infra/modules/observability/main.tf:84`, `:88-189`).
  - La couche ne lit que les contrats `bff` et `agent/log-group` (`infra/layers/observability/main.tf:7-25`).
  - Les métriques du Runtime comptent les erreurs d'enveloppe comme des succès (`docs/adr/0081-enveloppe-des-reponses-du-runtime.md:40`).
  - Le BFF regroupe toute indisponibilité de l'agent sous `reason: "agent"` (`src/rag_bff/handler.py:168-169`).
- **Impact :** les pannes vues du visiteur sont bien comptées (500 et 503 du BFF). Mais une panne de la Lambda d'outils, une rafale de refus Cedar et la suspension de Bedrock déclenchent la même alarme `upstream-unavailable`, sans cause distincte ; la saturation du Runtime n'est pas suivie. Tant que Bedrock est suspendu, cette alarme passe en ALARM à chaque visite et masque toute autre cause.
- **Recommandation :**
  - alarme `Errors` et `Throttles` sur la Lambda d'outils ;
  - alarmes sur les métriques gratuites de l'espace `AWS/Bedrock-AgentCore` (citées par `docs/adr/0085-agentcore-observability.md:26`) pour le Runtime et la Gateway, en choisissant les métriques d'après la documentation du service ;
  - propager la cause (`paused`, outil, modèle) de l'enveloppe jusqu'au journal du BFF, et filtrer la métrique `UpstreamUnavailable` par cause.

### [INFO] OPS-F8 — Pas de SLO formalisé ; alerte sur un seul canal e-mail ; `Owner` absent — _toujours ouvert_
- **Preuves :**
  - L'unique abonnement est un e-mail (`infra/modules/observability/main.tf:43-47`), à reconfirmer après chaque `up` (`scripts/env.sh:163-167`).
  - Aucun SLO dans `docs/`.
  - `default_tags` sans `Owner` (`infra/envs/dev/bff/providers.tf:4-12`).
- **Impact :** acceptable pour un seul exploitant. La migration ajoute deux sauts : le démarrage à froid d'environ 5 s (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:53`) rend un objectif de latence d'autant plus utile.
- **Recommandation :** SLO simple (non-5xx hors pause, p95 à chaud), seuils alignés ; retirer `Owner` de la convention annoncée ou l'ajouter.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| OPS-01 | Infrastructure et opérations décrites en code (pas de dérive manuelle) | Met | Chaîne AgentCore, Transaction Search et piste en Terraform (`infra/modules/agent-runtime/main.tf:151-233`, `docs/adr/0085-agentcore-observability.md:20`, `docs/adr/0087-securite-des-roles-et-des-conversations.md:34-37`) ; orchestration `scripts/env.sh:153-159` ; plan enregistré `scripts/apply-layer.sh:20-37` ; résiduel hors Terraform documenté (e-mail SSM `infra/layers/observability/main.tf:36-39`, interrupteur `docs/adr/0073-…:38`). L'application manuelle relève d'OPS-02 et d'OPS-F3 |
| OPS-02 | Pipeline CI/CD avec construction, tests et déploiement automatisés | Partial | PR : pre-commit et 14 plans (`.github/workflows/pull-request.yml:54-61`, `:74`) ; déploiement automatisé seulement pour l'ancienne architecture, suspendu (`.github/workflows/deploy-dev.yml:32-51`, `:122-129`) ; chaîne servie appliquée à la main → OPS-F3, OPS-F9 |
| OPS-03 | Déploiements petits et réversibles ; stratégie de retour arrière définie | Partial | Lambda : alias, évaluation avant bascule, retour arrière en secondes (`docs/adr/0065-…:13-22`, `scripts/lambda-release.sh:9`) ; Runtime : `endpoint_version` (`infra/modules/agent-runtime/main.tf:183-188`) ; mais BFF et Runtime basculent à l'`apply` (`infra/modules/bff/main.tf:140-148`) → OPS-F2 ; https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/ops_mit_deploy_risks_auto_testing_and_rollback.html |
| OPS-04 | Journaux structurés et centralisés (corrélation, pas de secrets) | Met | BFF JSON sans contenu, deux identifiants (`src/rag_bff/handler.py:155-172`) ; Runtime JSON, conservation 14 jours (`infra/modules/agent-runtime/main.tf:224-233`) ; contenu masqué hors dev (`infra/layers/agent/main.tf:57-72`) |
| OPS-05 | Métriques des signaux d'or (latence, trafic, erreurs, saturation) | Met | Au point d'entrée : latence p50/p95, trafic, erreurs internes et amont, limitations (`infra/modules/observability/main.tf:56-63`, `:88-189`, `:265-285`) ; refus et tokens lus côté Runtime (`:57`, `:61-62`) ; composants internes non couverts → OPS-F10 |
| OPS-06 | Traçage distribué / corrélation des requêtes | Met | ADOT + X-Ray actif, trace BFF → Runtime → Memory → Gateway → outil → modèle (`docs/adr/0085-agentcore-observability.md:32`, `:49`) ; `request_id` + `runtime_request_id` (`src/rag_bff/handler.py:158-160`) ; résiduel (page, intérieur de la Gateway) → OPS-F5 |
| OPS-07 | Alarmes exploitables liées à des SLI ; chemin de notification défini | Partial | 7 alarmes + SNS e-mail (`infra/modules/observability/main.tf:13-47`, `:88-230`) ; ni SLO, ni alarme sur le chemin public, ni lien vers une procédure → OPS-F1, OPS-F4, OPS-F8, OPS-F10 ; https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/ops_workload_observability_create_alerts.html |
| OPS-08 | Runbooks / documentation d'exploitation | Partial | Scripts documentés (`scripts/env.sh:2-16`, `scripts/lambda-release.sh:3-10`) ; procédures dans les ADR (`docs/adr/0069-…:19-38`, `docs/adr/0073-…:19-22`, `docs/adr/0087-…:45-51`) ; pas de runbook consolidé → OPS-F4 |
| OPS-09 | Contrôles de santé (disponibilité, état prêt) | Partial | `/ping` du Runtime servi par le SDK (`docs/adr/0079-contrat-http-du-runtime.md:13`) ; `/api/health` du BFF superficiel et non sondé (`src/rag_bff/handler.py:119-120`) → OPS-F1 |
| OPS-10 | Gestion de configuration et parité des environnements | Partial | Modules de couche partagés dev/prod (`infra/envs/dev/observability/main.tf:5-13`), identité vérifiée (`scripts/env.sh:113-116`) ; prod sans racines AgentCore (`infra/envs/prod/` = `app`, `data`, `edge`, `observability`, prévu à P8.14) ; valeurs dupliquées → OPS-F7 |
| OPS-11 | Tests automatisés comme porte de publication | Partial | pytest et pre-commit en PR (`.github/workflows/pull-request.yml:54-61`) ; garde-fous `evaluate.py --gate` et `evaluate_agentcore.py --gate` (`scripts/evaluate_agentcore.py:55`, `:275`), le second hors CI ; tests non rejoués au déploiement → OPS-F6, OPS-F9 |
| OPS-12 | Retour d'expérience après incident | Partial | Incidents → ADR (`docs/adr/0073-…:11`, `docs/adr/0071-…:12`, `docs/adr/0085-…:56`) ; journal `APPRENTISSAGE.md:5282-5378` ; pas de modèle de post-mortem ni de budget d'erreur |
| OPS-13 | Étiquetage pour la responsabilité opérationnelle | Met | `default_tags` Project/Environment/Component/ManagedBy/Repository dans les nouvelles couches (`infra/envs/dev/bff/providers.tf:4-12`) ; `Owner` absent (OPS-F8) |
| OPS-14 | Tableaux de bord de visibilité opérationnelle | Met | `infra/modules/observability/main.tf:239-317` (7 widgets ; erreurs lues dans les journaux du BFF et du Runtime, `:233-237`, `:306-313`) |

Calcul : (1,5 + 0,75 + 0,5 + 1,5 + 1 + 1 + 0,5 + 0,5 + 0,5 + 0,5 + 0,5 + 0,25 + 0,5 + 0,5) / 14 = 10,0 / 14 = **71,4 → 71**. Seule évolution de la grille : OPS-06 passe de Partial à Met (+3 points).

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Workflow `drift` planifié : les 14 plans de la PR, rôle de lecture seule, échec sur le code 2 (OPS-F3) | S |
| P1 | Alarme CloudFront `5xxErrorRate` et sonde planifiée de `/api/health` et de la page par CloudFront (OPS-F1) | S |
| P1 | Avant P8.14 : `endpoint_version` épinglé hors dev, évaluation par les juges avant de l'avancer, `runtime-release.sh` ; alias du BFF déplacé par la CI (OPS-F2) | M |
| P2 | `docs/exploitation.md` (une section par alarme, procédures AgentCore), lien dans chaque `alarm_description` (OPS-F4) | S |
| P2 | Interrupteur appliqué aussi au lancement manuel de `deploy-dev` ; workflow manuel « vérification AgentCore » (`simulate_iam.py`, `evaluate_agentcore.py`) (OPS-F9) | S |
| P2 | Alarmes sur la Lambda d'outils et sur les métriques `AWS/Bedrock-AgentCore` ; cause de l'indisponibilité propagée jusqu'au BFF (OPS-F10) | S |
| P3 | `request_id` affiché par la page ; traces de la Gateway et de la Lambda d'outils (OPS-F5) | S |
| P3 | Tests rejoués en tête de `deploy-prod` et de la future CI AgentCore (OPS-F6) | S |
| P3 | `timeout` dans le contrat `bff`, lu par `observability` ; `RAG_MAX_*` en variables de couche (OPS-F7) | S |
| P3 | SLO simple, seuils alignés ; convention `Owner` (OPS-F8) | S |

## Notes et hypothèses

- Mode statique (live_aws = OFF). L'existence réelle des alarmes, la confirmation de l'abonnement SNS (encore « en attente » au moment de l'ADR-0083) et le tableau de bord ne sont pas vérifiés dans le compte. Les verdicts reposent sur le code et les constats écrits des ADR.
- Le serveur MCP de documentation AWS n'était pas disponible. Les critères s'appuient sur les URL déjà citées par l'audit du 2026-10-21 et par les ADR. Aucune nouvelle URL n'a été introduite. Les noms précis des métriques `AWS/Bedrock-AgentCore` ne sont pas donnés (OPS-F10) : ils sont à prendre dans la documentation du service.
- Contexte respecté, sans compter d'oubli :
  - Bedrock suspendu ;
  - prod sans couches ;
  - retrait de l'ancienne Lambda et de LangFuse, et réécriture de la CI, à P8.14 ;
  - `DEV_DEPLOY_ENABLED=false` ;
  - test d'intrusion reporté ;
  - couches AgentCore appliquées à la main.

  Les constats OPS-F2, OPS-F3 et OPS-F9 ne portent que sur le risque résiduel de ces choix (modules par défaut repris en prod, absence de détection de dérive, lancement manuel toujours possible), avec une sévérité Medium au plus.
- Renvois sans double comptage :
  - multi-AZ et RTO/RPO : Fiabilité (03) ;
  - duplication des valeurs (OPS-F7) : Terraform (08) et Modularité ;
  - CVE OpenTelemetry acceptée (`pip-audit-prod.txt`), piste CloudTrail et rôle de plan : Sécurité ;
  - coût des juges et de Transaction Search : Coût.
- Résultats des analyseurs du paquet de contexte : checkov 527 réussis, 0 échec, 108 exceptions justifiées ; tflint sans constat. Rien de propre à ce pilier.
- Fichiers lus en détail :
  - les 3 workflows ;
  - `scripts/{env,apply-layer,lambda-release}.sh` ;
  - `infra/modules/{observability,bff,agent-runtime}` (parties d'exploitation) ;
  - `infra/layers/{observability,agent,app}` (extraits) ;
  - `src/rag_bff/handler.py`, `web/app.js` (erreurs) ;
  - les ADR 0065, 0067 à 0071, 0073, 0079 à 0083, 0085 à 0087 ;
  - `docs/roadmap-agentcore.md`.

  Ont été échantillonnés : `scripts/evaluate_agentcore.py`, `evaluate.py`, `call_api.py`, `.pre-commit-config.yaml` et les titres d'`APPRENTISSAGE.md`.
