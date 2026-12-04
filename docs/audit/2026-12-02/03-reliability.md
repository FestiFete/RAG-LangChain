# Fiabilité (Reliability) — Audit

**Score précédent (2026-10-23) :** 69/100 → **actuel :** 73/100

**Score :** 73/100  **Maturité :** 3 (Defined)  **Couverture :** 92 %  **Confiance :** high
**Applicable :** oui

## Charte et périmètre

Ce pilier évalue la capacité de la charge de travail à remplir sa fonction correctement et de façon constante, et à se rétablir après une défaillance : tolérance aux pannes, redondance, objectifs de reprise, sauvegardes, nouvelles tentatives et idempotence, sécurité des changements (au niveau des résultats : retour arrière, canari, bascule évaluée).

Hors périmètre, avec renvoi : la montée en charge et l'élasticité relèvent de **Scalability (11)** (exécutions réservées : BFF 1 en dev, 2 en prod) ; le débit et la latence relèvent de **Performance Efficiency (04)** ; la mécanique du pipeline, le runbook et les alarmes en tant qu'outil d'exploitation relèvent de **Operational Excellence (01)** ; le budget et le coupe-circuit relèvent de **Cost Optimization (05)**, ici seulement pour leur effet sur la disponibilité.

Ancrage documentaire (serveur MCP de documentation AWS consulté pour cet audit) :
- Principes de conception du pilier : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/rel-dp.html
- REL05-BP01, dégradation gracieuse : https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_mitigate_interaction_failure_graceful_degradation.html
- REL05-BP03, limiter les nouvelles tentatives : https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_mitigate_interaction_failure_limit_retries.html
- Versions et endpoints d'AgentCore Runtime (`DEFAULT` suit la dernière version ; un endpoint nommé ne bouge que sur mise à jour explicite ; retour arrière en repointant l'endpoint) : https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html
- Alias Lambda : https://docs.aws.amazon.com/lambda/latest/dg/configuration-aliases.html
- Quotas `bedrock-runtime` : https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html

Contexte pris en compte (ne compte pas comme un oubli) : démo pédagogique publique, compte unique, budget de 20 $ par mois, un seul mainteneur, une seule région (ADR-0030) ; filtre d'attaques volontairement en détection (ADR-0096) ; second appelant du Runtime en dev seulement (ADR-0098). **Dev et prod sont en service sur AgentCore depuis le 2026-12-01.** Le chemin évalué en priorité est celui qui sert le public : CloudFront → BFF → Runtime (endpoint `live`) → Gateway (Cedar) → Lambda d'outils → S3 Vectors, plus Memory.

## Différentiel avec le 2026-10-23

| id | sévérité (avant → actuelle) | titre | statut | preuve actuelle |
|----|-----------|-------|--------|-----------------|
| REL-F4 | Medium → Low | `live` suit la dernière version ; pas d'évaluation avant la bascule ; retour arrière non persistant | Partiellement corrigé | Corrigé : candidat évalué sur `DEFAULT` avant la bascule en dev (`.github/workflows/deploy-dev.yml:154-159`, `.github/workflows/deploy-dev.yml:171-241`) ; prod : image identique à la dev à l'empreinte près, AgentCore Evaluations, contrôle et retour arrière automatique (`.github/workflows/deploy-prod.yml:53-75`, `.github/workflows/deploy-prod.yml:136-152`) ; comportement de l'alias du BFF clarifié (`infra/modules/bff/main.tf:156-158`, `docs/exploitation.md:50`). Reste : retour arrière manuel par `-var`, défait par `scripts/env.sh:155` et par le job `promote` (`.github/workflows/deploy-dev.yml:239-241`) |
| REL-F10 | Medium | `everything.sh` n'a pas suivi la migration | Corrigé | `down` supprime le dépôt `rag-agent` et le retire de l'état (`scripts/everything.sh:141-147`) ; `up` reconstruit l'image de chaque `envs/*/agent` depuis son commit, avec `Dockerfile.runtime` (`scripts/everything.sh:203-217`) ; `env.sh up` vérifie l'image de l'agent avant de commencer (`scripts/env.sh:129-136`) ; ADR-0090 (`docs/adr/0090-cycle-de-vie-agentcore-et-gains-rapides-de-l-audit.md:15`) |
| REL-F1 | Low | Pas de disjoncteur ni de réponse dégradée sans LLM | Toujours ouvert | Aucun mode dégradé dans `src/` ni `web/` (recherche `degraded` : aucun résultat) ; options toujours écartées : `docs/adr/0064-robustesse-de-l-api-delais-503-et-index-protege.md:41-43` |
| REL-F2 | Low | Durée totale de l'agent non bornée ; mémoire écrite après un 503 | Toujours ouvert | Pas d'échéance transmise au Runtime ; `remember` sans condition d'échéance (`src/rag_app/runtime.py:76-80`, `src/rag_app/memory.py:55-61`) ; la page n'a toujours ni `AbortController` ni message propre à 502/504 (`web/app.js:184-189`) |
| REL-F5 | Low | RTO/RPO non définis ; reprise jamais exercée de bout en bout | Toujours ouvert | Aucune occurrence de « RTO » ou « RPO » dans `docs/` hors rapports d'audit ; `up` « pas exécuté de bout en bout » (`docs/adr/0069-destruction-integrale-et-reconstruction-depuis-zero.md:54`), et aucune trace d'une exécution complète de la version AgentCore d'`everything.sh up` |
| REL-F6 | Low | Quotas Bedrock et AgentCore non recensés ; limitation sans alarme propre | Partiellement corrigé | Alarme `agentcore-throttles` (`infra/modules/observability/main.tf:356-398`, en service : `rag-{dev,prod}-agentcore-throttles`) ; nouvel essai de la page sur 429 (`web/app.js:95-122`) ; quotas toujours absents des ADR ; Haiku 4.5 inter-régions plafonné à 50 requêtes/min pour tout le compte (`service-quotas list-service-quotas --service-code bedrock`) |
| REL-F7 | Low → Medium | Rayon d'impact à l'échelle du compte | Toujours ouvert, **matérialisé** | La prod a répondu 503 de 18:13 à 18:18 le 2026-12-01 pendant un test du coupe-circuit mené sur la dev seule (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:11`, `docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:19-21`, `APPRENTISSAGE.md:5463-5464`) |
| REL-F9 | Low | Contrôle de santé superficiel ; ni sonde ni alarme 5xx CloudFront | Toujours ouvert | `src/rag_bff/handler.py:127-128` ; aucune alarme `rag-*` en us-east-1 (`cloudwatch describe-alarms --region us-east-1` : vide) ; aucun canari (`synthetics describe-canaries` : vide) ; 5xx CloudFront au tableau de bord seulement (`infra/modules/observability/main.tf:495-498`) |
| REL-F11 | Low | Modes dégradés ni comptés ni alarmés : mémoire indisponible invisible | Partiellement corrigé | Alarme `memory-system-errors` (`infra/modules/observability/main.tf:334-354`, en service) ; mais l'événement `memory_unavailable` de l'agent (`src/rag_app/runtime.py:53`, `src/rag_app/runtime.py:74`, `src/rag_app/runtime.py:80`) n'a toujours ni filtre de métrique ni alarme (`infra/modules/observability/main.tf:56-66`) |
| REL-F12 | Low | Sauvegarde des vecteurs ponctuelle, sur le poste local | Partiellement corrigé | Bedrock est revenu et les contextes des extraits sont versionnés (`data/chunk_contexts.json`, `docs/exploitation.md:60-70`) : l'index se recalcule de façon déterministe. Mais la dernière sauvegarde locale date du 2026-10-26 (`backups/vectors-dev-20261026T145907Z.json`), avant la recréation des index (`s3vectors list-indexes` : dev 2026-11-30, prod 2026-12-01) et avant les extraits enrichis (ADR-0101) |

REL-F3 et REL-F8, corrigés au 2026-10-23, le restent (`infra/modules/vector-store/main.tf:31` ; LangFuse retiré de la prod, ADR-0089).

Bilan : **1 corrigé, 4 partiellement corrigés, 5 toujours ouverts, 0 sans objet**. Nouveaux constats : REL-F13 et REL-F14.

## Ce que la reconstruction apporte au pilier

- **Évaluer avant de servir, en dev (ADR-0098)** : la couche `agent` est appliquée avec `live` figé sur la version servie. La nouvelle version n'est joignable que par `DEFAULT`. La CI l'évalue (garde-fou de référence et jeu adversarial), et `live` ne bascule que si les deux portes sont vertes (`.github/workflows/deploy-dev.yml:133-159`, `.github/workflows/deploy-dev.yml:213-241`). C'est le schéma bleu/vert que décrit la documentation d'AgentCore. Vérifié sur le compte : dev `live` = `DEFAULT` = version 4, sur 4 versions conservées (`bedrock-agentcore-control list-agent-runtime-endpoints`, `list-agent-runtime-versions`).
- **Promouvoir, pas reconstruire, en prod (ADR-0099)** : `deploy-prod` refuse une image dont l'empreinte n'est pas celle que `live` sert en dev, lance AgentCore Evaluations sur la dev, bascule, contrôle la prod par son BFF et revient automatiquement à la version précédente si le contrôle est rouge (`.github/workflows/deploy-prod.yml:53-75`, `.github/workflows/deploy-prod.yml:86-97`, `.github/workflows/deploy-prod.yml:136-152`). Le premier déploiement a échoué deux fois sans toucher de visiteur (`APPRENTISSAGE.md:5536-5540`).
- **Coupe-circuit prouvé (ADR-0100)** : le chemin « en pause » (503, `Retry-After: 3600`) a été déclenché en vrai. C'est la première injection de panne réelle sur le compte. Le test a aussi révélé le couplage dev/prod (REL-F7).
- **Filtre d'attaques qui ne bloque jamais le service** : une panne de Bedrock Guardrails rend un verdict `error`, la question passe, l'événement `guardrail_unavailable` est journalisé et alarmé (`src/rag_bff/guardrail.py:71-85`, `src/rag_bff/handler.py:143-144`, `infra/modules/observability/main.tf:145`, `tests/test_guardrail.py:146`). Délai de 1 s + 2 s, sans nouvelle tentative (`src/rag_bff/guardrail.py:53`), déduit du délai de lecture du Runtime (`infra/modules/bff/main.tf:125`).
- **Nouvel essai de la page, limité au cas sûr** : seul le 429 (la Lambda n'a pas tourné, donc rien n'a été facturé) est réessayé, après 3, 6 puis 10 s. Le 403 du WAF et les 5xx ne le sont pas (`web/app.js:95-122`, `web/app.js:184-185`).
- **Alarmes AgentCore (ADR-0095)** : erreurs système du Runtime et de la Gateway, limitations, erreurs de Memory, refus Cedar, sessions. 28 alarmes en service, toutes à l'état OK, vers `rag-<env>-alerts` (`contexte/aws/alarmes.json`).
- **Cycle de vie remis à jour (ADR-0090)** : `everything.sh` et `env.sh` connaissent l'agent (REL-F10 corrigé).

## Points forts

- **Bascule bleu/vert évaluée, avec retour arrière automatique en prod** : `DEFAULT` pour le candidat, `live` figé, portes de qualité, bascule conditionnelle ; en prod, même image à l'empreinte près et retour à la version précédente si rouge. _Preuves : `.github/workflows/deploy-dev.yml:154-159`, `.github/workflows/deploy-dev.yml:213-241`, `.github/workflows/deploy-prod.yml:53-71`, `.github/workflows/deploy-prod.yml:136-152`, `infra/modules/agent-runtime/main.tf:184-189`, https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html_
- **Classement complet des erreurs amont, de bout en bout** : limitation, indisponibilité, pause, délai dépassé et panne d'outil deviennent chacun un 503 avec son `Retry-After` ; le reste est un 500 sans fuite ; l'enveloppe du Runtime est retraduite par le BFF, y compris le coupe-circuit appliqué au BFF lui-même. _Preuves : `src/rag_app/errors.py:39-72`, `src/rag_bff/handler.py:153-173`, `src/rag_bff/handler.py:175-194`, `tests/test_bff.py:55`, `tests/test_bff.py:81`, `tests/test_bff.py:87`_
- **Délais explicites et bornés sur tous les appels distants** : clients AWS de l'agent (3 s, 10 s, mode `standard`, 2 tentatives), Lambda d'outils réglée de même, Gateway à 20 s, filtre à 1 + 2 s sans nouvelle tentative, BFF sans nouvelle tentative avec un délai de lecture déduit du délai de la Lambda (22 s en prod, vérifié sur `rag-prod-bff:live`). _Preuves : `src/rag_app/providers.py:19-22`, `src/rag_tools/handler.py:36`, `src/rag_app/gateway.py:148-149`, `src/rag_bff/guardrail.py:53`, `src/rag_bff/handler.py:53-61`, `infra/modules/bff/main.tf:125`, `lambda get-function-configuration rag-prod-bff:live` (Timeout 30, `RAG_RUNTIME_READ_TIMEOUT_S` 22)_
- **Dépendances non essentielles dégradables** : panne de Memory → réponse sans contexte ; panne du filtre → question transmise et alarme. _Preuves : `src/rag_app/runtime.py:68-80`, `tests/test_runtime.py:79`, `src/rag_bff/guardrail.py:71-85`, `tests/test_guardrail.py:118`, `tests/test_guardrail.py:146`_
- **Calcul sans état critique** : microVM par session (300 s d'inactivité, 1 h au plus, vérifié en prod), conversation dans AgentCore Memory, vecteurs dans S3 Vectors, état Terraform versionné et protégé. _Preuves : `bedrock-agentcore-control get-agent-runtime rag_prod_agent-u1iLISFDcJ` (`idleRuntimeSessionTimeout` 300, `maxLifetime` 3600), `infra/bootstrap/main.tf:21-27`, `contexte/aws/s3.txt` (`rag-tfstate-*` : versionnage Enabled)_
- **Index protégé et reconstructible** : `prevent_destroy`, copie en miroir sans Bedrock, et désormais ingestion déterministe grâce aux contextes versionnés ; `deploy-prod` ne copie que dans un index vide. _Preuves : `infra/modules/vector-store/main.tf:31`, `scripts/copy_vectors.py`, `data/chunk_contexts.json`, `.github/workflows/deploy-prod.yml:100-114`_
- **Panne réelle injectée et observée** : coupe-circuit déclenché de bout en bout ; 503 « en pause » vu par la page. _Preuves : `docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:11-21`_
- **Surveillance des dépendances AgentCore** : 28 alarmes, dont erreurs système, limitations et Memory. _Preuves : `infra/modules/observability/main.tf:288-398`, `contexte/aws/alarmes.json`_

## Faiblesses / constats

### [MEDIUM] REL-F7 — Rayon d'impact à l'échelle du compte : le couplage dev/prod a coupé la prod le 2026-12-01 (toujours ouvert, matérialisé)
- **Preuves :** test du coupe-circuit « sur la dev seule » (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:11`) ; « la prod a répondu 503 de 18:13 à 18:18 » et rôles de prod détachés à la main (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:19-21`, `APPRENTISSAGE.md:5463-5464`) ; un seul budget de 20 $ et une seule action `APPLY_IAM_POLICY` sur les 6 rôles dev et prod (`contexte/aws/budgets.json`, `infra/account/main.tf:25`) ; quota Haiku 4.5 inter-régions de 50 requêtes/min commun au compte (`service-quotas list-service-quotas --service-code bedrock`) ; remède seulement procédural, « une application = un seul changement » (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:32`).
- **Impact :** le risque était accepté tant que la prod n'existait pas. Il s'est réalisé dès le jour de sa mise en service : une opération sur la dev a coupé la prod pendant 5 minutes. Le coupe-circuit, une dérive de coût de la dev, ou des évaluations de CI qui consomment le quota de requêtes du modèle peuvent couper ou limiter la prod. La parade actuelle est une règle à respecter à la main.
- **Recommandation :** deux budgets et deux actions, un par environnement, chacun sur les seuls rôles de son environnement, en gardant un plafond de compte au-dessus ; tests du coupe-circuit sur la seule action de la dev. Recenser le quota de requêtes du modèle et réserver la capacité de la prod (REL-F6).
- **Solution alternative :** un compte par environnement (AWS Organizations ; le compte est déjà un paramètre, ADR-0028). Avantages : budgets, quotas, coupe-circuit et CloudTrail isolés. Inconvénients : deux comptes à gérer, OIDC et SSO à dupliquer. Effort M. Impact sur les autres piliers : sécurité +, coût neutre, excellence opérationnelle −. Renvoi : SEC, COST, ARC.

### [LOW] REL-F4 — Retour arrière manuel non persistant : `env.sh up` ou une bascule suivante resservent la version défectueuse (partiellement corrigé)
- **Preuves :** procédure de retour arrière par `-var endpoint_version=<N>`, écrite nulle part (`docs/exploitation.md:48`, `infra/envs/prod/agent/variables.tf:29`) ; `env.sh up` applique la couche `agent` sans `endpoint_version` (`scripts/env.sh:155`), donc `live` repasse sur la dernière version (`infra/modules/agent-runtime/main.tf:187`) ; en dev, le job `promote` réapplique sans `endpoint_version` dès que les portes sont vertes (`.github/workflows/deploy-dev.yml:239-241`).
- **Impact :** les retours arrière automatiques sont corrects. Le retour arrière manuel, lui, sert justement quand les portes n'ont pas vu la régression. La prochaine fusion dans `develop`, même sans rapport avec l'agent, réévalue alors `DEFAULT`, qui est toujours la version défectueuse : les portes, qui ne la voient pas, la laissent passer, et `promote` la remet en service. `env.sh up` fait de même sans évaluation.
- **Recommandation :** soit inscrire la version retenue dans `terraform.tfvars` (`endpoint_version`, par PR), soit documenter que le retour arrière durable passe par l'ancienne `image_tag` (`docs/exploitation.md:49`) et faire suivre tout retour arrière manuel de cette PR, sans délai. Faire lire à `env.sh up` la version servie, comme la CI (`.github/workflows/deploy-dev.yml:135-146`).
- **Solution alternative :** aucune nécessaire.

### [LOW] REL-F13 — La porte et le retour arrière ne couvrent que le Runtime : outils, Gateway et BFF sont servis sans évaluation préalable ni retour arrière automatique (nouveau)
- **Preuves :** la Lambda d'outils n'est pas versionnée et la Gateway vise son ARN non qualifié (`infra/modules/agentcore-gateway/main.tf:179` ; `lambda get-function-configuration rag-prod-tools` → `$LATEST`) ; les couches `tools`, `gateway` et `bff` sont appliquées avant l'évaluation en dev et avant la bascule en prod (`.github/workflows/deploy-dev.yml:150-161`, `.github/workflows/deploy-prod.yml:115-126`) ; le retour arrière de prod ne repointe que `live` du Runtime (`.github/workflows/deploy-prod.yml:148-152`) ; limite reconnue (`docs/adr/0098-ci-dev-agentcore-evaluation-du-candidat-avant-bascule.md:54`) ; nouvelle version servie environ 5 minutes avant le contrôle en prod (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:56`).
- **Impact :** une régression des outils (recherche, schéma), d'une politique Cedar ou du BFF atteint immédiatement les visiteurs de la `live` déjà en service. En prod, un contrôle rouge ramène le Runtime en arrière, mais laisse en place les outils et le BFF défectueux : le retour arrière ne répare rien, et le job se contente d'échouer. Gravité faible : composants minces, dev d'abord, image identique.
- **Recommandation :** publier des versions de la Lambda d'outils et viser un alias `live` depuis la Gateway, ou au minimum noter, avant la release, la version des outils et du BFF pour les repointer dans l'étape de retour arrière de `deploy-prod`. Ajouter au runbook le cas « contrôle rouge causé par les outils ».
- **Solution alternative :** une seconde cible de Gateway « candidate » réservée au candidat de la dev. Plus complet, mais une cible et une politique de plus. Effort M.

### [LOW] REL-F1 — Pas de réponse dégradée sans LLM ni disjoncteur (toujours ouvert)
- **Preuves :** options écartées (`docs/adr/0064-robustesse-de-l-api-delais-503-et-index-protege.md:41-43`) ; `get_article` lit le texte sans Bedrock (`src/rag_tools/tools.py:106-131`), mais toute erreur amont du modèle devient un 503 (`src/rag_app/service.py:97-105`) ; aucun mode `degraded` dans `src/` ni `web/`. Référence : REL05-BP01.
- **Impact :** inchangé. Pendant une pause du coupe-circuit (1 h au moins, `Retry-After: 3600`), la démo est entièrement indisponible, même pour « Que dit l'article 89 ? ». Le disjoncteur devait être « revu avec la prod » : il ne l'a pas été.
- **Recommandation :** en `paused` ou `unavailable`, si `get_article` a renvoyé un texte, répondre en 200 avec le texte exact, ses sources et `degraded: true`, affiché par la page.
- **Solution alternative :** réponses précalculées pour les questions d'exemple, servies en statique sur 503. Effort S.

### [LOW] REL-F2 — Durée totale de l'agent non bornée par l'échéance du BFF ; échange enregistré après un 503 (toujours ouvert)
- **Preuves :** échéance du BFF à 22 s en prod (`lambda get-function-configuration rag-prod-bff:live`) ; pas d'échéance côté Runtime : modèle (3 + 10) s × 2 par appel (`src/rag_app/config.py:41-43`), Gateway 20 s (`src/rag_app/gateway.py:148-149`), 10 étapes au plus (`infra/layers/agent/main.tf:137`) ; `remember` sans condition d'échéance ni clé d'idempotence (`src/rag_app/runtime.py:76-80`, `src/rag_app/memory.py:55-61`) ; page sans `AbortController`, 502/504 rendus par le message générique (`web/app.js:184-189`).
- **Impact :** rare et bénin : travail facturé après le 503, et question dupliquée dans le contexte relu si le visiteur la repose.
- **Recommandation :** transmettre une échéance au Runtime et ne pas enregistrer l'échange si elle est dépassée ; `AbortController` côté page.
- **Solution alternative :** réduire `RAG_MAX_GRAPH_STEPS` et `aws_max_attempts` pour que le pire cas tienne sous 22 s. Effort S.

### [LOW] REL-F5 — RTO/RPO toujours non définis ; reconstruction AgentCore jamais exercée de bout en bout (toujours ouvert)
- **Preuves :** aucune occurrence de « RTO » ou « RPO » dans `docs/` hors audits ; `up` jamais exécuté en entier (`docs/adr/0069-destruction-integrale-et-reconstruction-depuis-zero.md:54`) ; le seul test réel (2026-10-22) portait sur l'ancienne architecture et s'est arrêté avant la prod (commit `6ee88ee`) ; procédure de reconstruction documentée (`docs/exploitation.md:130-138`).
- **Impact :** le script est désormais juste sur le papier (REL-F10 corrigé), mais on ne sait ni combien dure une reprise ni ce qu'on accepte de perdre. Avec la prod en service, cela devient une vraie lacune.
- **Recommandation :** un ADR court : RTO (par exemple 4 h), RPO (0 pour le code, le corpus et les contextes ; perte acceptée pour les conversations, 7 jours de toute façon ; vecteurs recalculables). Mesurer une fois `env.sh down dev` puis `env.sh up dev` (sans toucher la prod).
- **Solution alternative :** aucune nécessaire.

### [LOW] REL-F6 — Quotas non recensés ; le quota de requêtes du modèle est commun à la dev, la prod et la CI (partiellement corrigé)
- **Preuves :** corrigé : alarme `agentcore-throttles` (`infra/modules/observability/main.tf:356-398`), nouvel essai de la page sur 429 (`web/app.js:95-122`). Reste : aucun ADR ne recense les quotas ; Haiku 4.5 inter-régions 50 requêtes/min et 5 M de tokens/min pour le compte, création de sessions du Runtime à 25 (`service-quotas list-service-quotas`, services `bedrock` et `bedrock-agentcore`) ; modèle de l'agent : `eu.anthropic.claude-haiku-4-5-20251001-v1:0` (`infra/layers/agent/variables.tf:35`) ; la limitation du modèle n'a pas d'alarme distincte (`reason: throttled` compté dans `UpstreamUnavailable`, `infra/modules/observability/main.tf:60`, `infra/modules/observability/main.tf:127`).
- **Impact :** faible au trafic actuel. Mais une évaluation de CI (51 questions, plusieurs appels au modèle chacune), une red team ou une session de mesure en dev consomment le même quota de 50 requêtes/min que la prod.
- **Recommandation :** un tableau des quotas utiles dans un ADR ; filtre `reason = "throttled"` et alarme dédiée ; éviter les campagnes d'évaluation pendant les présentations publiques.
- **Solution alternative :** aucune nécessaire. Renvoi REL-F7.

### [LOW] REL-F9 — Contrôle de santé superficiel ; ni sonde synthétique ni alarme 5xx CloudFront (toujours ouvert)
- **Preuves :** `/api/health` renvoie `ok` sans rien vérifier (`src/rag_bff/handler.py:127-128`) ; aucune alarme en us-east-1 (`cloudwatch describe-alarms --region us-east-1 --alarm-name-prefix rag-` : vide) ; aucun canari (`synthetics describe-canaries` : vide) ; 5xx CloudFront au tableau de bord seulement (`infra/modules/observability/main.tf:495-498`).
- **Impact :** avec une prod publique, une panne de la façade (OAC, WAF, distribution, Function URL) passe inaperçue tant que personne ne prévient. Renvoi OPS.
- **Recommandation :** alarme `5xxErrorRate` CloudFront en us-east-1 et sonde quotidienne gratuite (cron GitHub Actions sur la page et `/api/health`).
- **Solution alternative :** CloudWatch Synthetics à faible fréquence (coût à arbitrer). Effort S.

### [LOW] REL-F11 — Mémoire indisponible côté agent toujours invisible (partiellement corrigé)
- **Preuves :** corrigé : `memory-system-errors` (`infra/modules/observability/main.tf:334-354`) ; reste : `memory_unavailable` (`src/rag_app/runtime.py:53`, `src/rag_app/runtime.py:74`, `src/rag_app/runtime.py:80`) sans filtre de métrique (`infra/modules/observability/main.tf:56-66`).
- **Impact :** une erreur côté client (droit retiré, identifiant de mémoire périmé, coupe-circuit) n'est pas une erreur système d'AgentCore : la fonction « questions de suivi » peut disparaître sans alerte.
- **Recommandation :** filtre `MemoryUnavailable` sur le groupe de l'agent et alarme à quelques occurrences par heure.
- **Solution alternative :** aucune nécessaire.

### [LOW] REL-F12 — Sauvegarde des vecteurs périmée et locale (partiellement corrigé)
- **Preuves :** dernière sauvegarde `backups/vectors-dev-20261026T145907Z.json` (hors dépôt, `.gitignore`) ; index recréés le 2026-11-30 (dev) et le 2026-12-01 (prod) (`s3vectors list-indexes`), puis réindexés avec les extraits enrichis (ADR-0101) ; recalcul possible et déterministe (`data/chunk_contexts.json`, `docs/exploitation.md:60-70`).
- **Impact :** faible : le risque principal a disparu avec le retour de Bedrock. Mais restaurer la sauvegarde existante remettrait l'ancien index, sans les extraits enrichis (Hit@4 46/50 au lieu de 49/50), sans que rien ne le signale.
- **Recommandation :** exporter après chaque réindexation (`copy_vectors.py export`) dans le bucket d'état versionné, ou noter dans le runbook que la reprise passe par l'ingestion, pas par `backups/`.
- **Solution alternative :** aucune nécessaire.

### [INFO] REL-F14 — La prod n'a qu'une version du Runtime : pas encore de cible de retour arrière (nouveau)
- **Preuves :** `bedrock-agentcore-control list-agent-runtime-versions rag_prod_agent-u1iLISFDcJ` → version 1 seulement, `live` = 1 ; « un premier déploiement rouge n'a pas de version précédente » (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:57`, `.github/workflows/deploy-prod.yml:149`).
- **Impact :** aucun aujourd'hui. Le retour arrière automatique ne sera disponible qu'à partir de la prochaine release.
- **Recommandation :** aucune action ; vérifier à la prochaine release que l'étape de retour arrière cible bien la version 1.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| REL-01 | Aucun point unique de défaillance critique | Met | Services régionaux gérés : Runtime (`PUBLIC`, `READY`, `get-agent-runtime`), Lambda, S3 Vectors, Memory, Gateway ; profils `eu.` inter-régions (`infra/layers/agent/variables.tf:35`) ; une seule région, choix accepté (ADR-0030) |
| REL-02 | RTO/RPO définis et stratégie de sauvegarde qui les tient | Partial | Stratégie codée et corrigée (`scripts/everything.sh:111-118`, `scripts/env.sh:138-153`), corpus et contextes versionnés ; aucun RTO/RPO (REL-F5) |
| REL-03 | Sauvegardes existantes, chiffrées, restauration testée | Partial | État versionné, chiffré, protégé (`infra/bootstrap/main.tf:21-27`, `contexte/aws/s3.txt`) ; export/import testés (ADR-0069) ; sauvegarde des vecteurs locale et périmée (REL-F12) ; reconstruction AgentCore jamais exercée (REL-F5) |
| REL-04 | Idempotence des opérations rejouées | Met | BFF sans nouvelle tentative (`src/rag_bff/handler.py:53-61`) ; page qui ne réessaie que le 429, sans exécution (`web/app.js:95-122`) ; ingestion et copie idempotentes ; `forget` rejouable (`src/rag_app/memory.py:63-69`) ; écart mineur : `remember` (REL-F2) |
| REL-05 | Backoff et gigue ; délais sur tous les appels distants | Met | `src/rag_app/providers.py:19-22`, `src/rag_tools/handler.py:36`, `src/rag_app/gateway.py:148-149`, `src/rag_bff/guardrail.py:53`, `src/rag_bff/handler.py:58-59` ; reste : somme non bornée (REL-F2) |
| REL-06 | File de lettres mortes / isolement en asynchrone | N/A | Aucun traitement asynchrone : Function URL et Gateway synchrones (exceptions checkov CKV_AWS_116 justifiées, `infra/modules/bff/main.tf:148`) |
| REL-07 | Dégradation gracieuse et disjoncteur | Partial | Memory (`src/rag_app/runtime.py:68-80`), filtre en panne transmis et alarmé (`src/rag_bff/guardrail.py:71-85`), outil en panne → 503 (`src/rag_app/gateway.py:120-121`) ; ni disjoncteur ni réponse sans LLM (REL-F1) |
| REL-08 | Contrôles de santé qui pilotent la reprise | Partial | `/ping` du Runtime par le SDK, remplacement géré par les plateformes, 28 alarmes (`contexte/aws/alarmes.json`) ; `/api/health` superficiel, ni sonde ni alarme CloudFront (REL-F9) |
| REL-09 | Quotas compris ; limitations gérées | Partial | Concurrence plafonnée (`contexte/aws/lambda-concurrence.txt`), alarmes de limitation Lambda et AgentCore (`infra/modules/observability/main.tf:182`, `infra/modules/observability/main.tf:356`), 429 réessayé par la page, limitation → 503 ; quotas non recensés, quota du modèle partagé (REL-F6) |
| REL-10 | Gestion sûre des changements | Met | Candidat évalué sur `DEFAULT` avant la bascule (`.github/workflows/deploy-dev.yml:154-241`) ; même image en prod, contrôle et retour arrière automatique (`.github/workflows/deploy-prod.yml:53-152`) ; versions immuables, image par empreinte, index protégé ; résiduels faibles : REL-F4, REL-F13 |
| REL-11 | État géré durablement | Met | Conversation dans Memory, pas dans la microVM ; vecteurs et état dans S3 ; cache reconstructible (`src/rag_app/runtime.py:37-44`) |
| REL-12 | Modes de défaillance testés | Partial | Tests unitaires des pannes (`tests/test_bff.py:81-87`, `tests/test_runtime.py:79`, `tests/test_guardrail.py:118-146`, 239 tests verts) ; coupe-circuit déclenché en vrai (ADR-0100) ; ni délai ni limitation injectés en environnement ; reconstruction non exercée |
| REL-13 | Rayon d'impact contenu | Partial | Runtime ← BFF seul en prod (`infra/envs/prod/agent/terraform.tfvars:12`), une microVM par session, concurrence plafonnée ; budget, coupe-circuit et quota du modèle communs au compte, incident du 2026-12-01 (REL-F7) |

Calcul : 12 critères applicables (REL-06 N/A), poids total 13,0. Crédits : 1,5 (REL-01) + 0,75 (REL-02) + 0,5 (REL-03) + 1,5 (REL-04) + 1,0 (REL-05) + 0,5 (REL-07) + 0,5 (REL-08) + 0,5 (REL-09) + 1,0 (REL-10) + 1,0 (REL-11) + 0,25 (REL-12) + 0,5 (REL-13) = 9,5, soit **73/100**, maturité **3 (Defined)**. Variation par rapport au 2026-10-23 : REL-10 passe de Partial à Met (+4 points), grâce à l'évaluation avant la bascule et au retour arrière automatique ; les résidus (REL-F4, REL-F13) restent de gravité faible. REL-13 reste Partial, et son constat monte d'un cran, car le couplage s'est matérialisé.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Séparer budget et action du coupe-circuit par environnement (plafond de compte au-dessus) ; tests du coupe-circuit sur la seule action de dev (REL-F7) | M |
| P1 | Alarme `5xxErrorRate` CloudFront (us-east-1) et sonde quotidienne gratuite de la page et de `/api/health` en prod (REL-F9) | S |
| P2 | Retour arrière persistant : `endpoint_version` par PR, ou retour à l'ancienne `image_tag` imposé après tout retour arrière manuel ; `env.sh up` qui fige `live` comme la CI (REL-F4) | S |
| P2 | Versions et alias `live` pour la Lambda d'outils ; retour arrière de `deploy-prod` étendu aux outils et au BFF (REL-F13) | M |
| P2 | Réponse dégradée sans LLM (texte exact de l'article, `degraded: true`) pendant une pause ou une indisponibilité (REL-F1) | S |
| P2 | ADR RTO/RPO ; mesurer `env.sh down dev` puis `up dev` (REL-F5) | M |
| P3 | Tableau des quotas (Haiku 50 req/min partagé, sessions AgentCore) et alarme `throttled` dédiée (REL-F6) | S |
| P3 | Filtre et alarme `MemoryUnavailable` (REL-F11) ; échéance transmise au Runtime et `AbortController` (REL-F2) | S |
| P3 | Export des vecteurs après chaque réindexation, dans le bucket d'état versionné (REL-F12) | S |

## Notes et hypothèses

- Mode **statique + AWS en lecture seule** (`rag-dev`, eu-west-3 ; us-east-1 pour les alarmes CloudFront). Appels faits pour ce pilier : `s3vectors list-indexes`, `bedrock-agentcore-control list-agent-runtime-endpoints`, `list-agent-runtime-versions`, `get-agent-runtime`, `lambda get-function-configuration`, `lambda list-aliases`, `lambda list-versions-by-function`, `cloudwatch describe-alarms` (us-east-1), `synthetics describe-canaries`, `service-quotas list-service-quotas`, `ssm get-parameter` sur des identifiants non secrets. Aucune valeur secrète lue, aucun verbe qui modifie.
- Documentation consultée par le serveur MCP de documentation AWS : versions et endpoints d'AgentCore Runtime (URL ci-dessus).
- Analyseurs relus (contexte partagé) : checkov 470 réussis, 0 échec, 93 exceptions justifiées (dont CKV_AWS_116, cohérent avec REL-06 N/A) ; tflint sans alerte ; pytest 239 réussis.
- Non vérifié : le comportement réel de `deploy-prod` en cas de contrôle rouge (jamais déclenché sur une prod qui a une version précédente, REL-F14) ; le pire cas de durée de l'agent n'a pas été mesuré.
- Non retenu comme constat, faute de preuve : la consommation réelle du quota de 50 requêtes/min par une campagne d'évaluation (aucune métrique de limitation observée, alarmes à l'état OK).
- Risques acceptés et documentés (ADR-0030, ADR-0064, ADR-0098:54, ADR-0099:56-57) : ils ont fait baisser la gravité. Aucun constat Critical ni High : aucune perte de données non reconstructible, et les pannes connues donnent des réponses honnêtes et réessayables.
- Renvois : concurrence → Scalability (11) ; alarmes, sonde et runbook → Operational Excellence (01) ; coupe-circuit et budgets → Cost Optimization (05) ; compte unique → Security et Architecture.
- Couverture de 92 % : tous les critères ont été évalués sur le code, les workflows, les ADR et le compte ; confiance élevée grâce aux vérifications en direct, sauf pour la reconstruction complète (jamais exercée).
