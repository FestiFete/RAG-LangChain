# Scalabilité (montée en charge) — Audit

**Score :** 88/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-23) :** 88/100 → **actuel :** 88/100

## Charte et périmètre

Cette dimension évalue la capacité du système à absorber une hausse de charge, de données ou d'utilisateurs : scalabilité horizontale, absence d'état, élasticité, partitionnement, absence de goulot, gestion de la charge (contre-pression), quotas et marge.

**Hors périmètre (renvois) :** efficacité par requête, démarrage à froid, latence → **04-performance-efficiency** ; reprise sur panne, redondance → **03-reliability** ; couplage lâche → **10-decoupling** ; alarmes et métriques → **01-operational-excellence** ; abus d'un visiteur anonyme → **02-security**.

**Cadrage voulu (inchangé) :** la démo publique est **volontairement plafonnée** (ADR-0026, ADR-0043, ADR-0051 : WAF 30 requêtes/IP/5 min ; BFF réservé à 1 en dev et 2 en prod ; limites dans le code ; budget et coupe-circuit). Ces plafonds ne sont pas comptés comme des défauts. La question reste : *si l'on relevait ces plafonds, le système monterait-il en charge, et sait-on où est le prochain mur ?*

**Ce qui a changé depuis le 2026-10-23 :** reconstruction A → E. Dev **et prod** sont en service sur AgentCore (CloudFront + WAF → BFF → Runtime → Gateway → Lambda d'outils → S3 Vectors ; Memory) ; l'ancienne Lambda et LangFuse sont retirés (ADR-0089). Réservations constatées en direct : dev-bff 1, dev-tools 2, prod-bff 2, prod-tools 4 (`contexte/aws/lambda-concurrence.txt`). Nouveautés utiles à ce pilier : `RAG_MAX_TOOL_CONCURRENCY` borne les appels d'outils parallèles d'une question (ADR-0090), cinq alarmes AgentCore dont `agentcore-throttles` et `agentcore-sessions-high` (ADR-0095), un filtre Guardrails appelé par le BFF à chaque question (ADR-0096), la page réessaie seule sur 429.

**Mode :** statique + AWS en lecture seule (`rag-dev`, eu-west-3). Les quotas Service Quotas (Bedrock, AgentCore) et les réglages Lambda du compte ont été lus le 2026-12-02 ; la session SSO a expiré ensuite : la règle de débit du WAF et le cycle de vie des sessions du Runtime n'ont pas pu être relus en direct, ils sont pris dans le dépôt et l'instantané `contexte/aws/`.

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| SCAL-F1 | Medium | Quotas Bedrock et AgentCore non inventoriés, pas de modèle de capacité ni d'essai de charge | Toujours ouvert | Aucun ADR de capacité parmi ADR-0088 à ADR-0101 ; la prod a été montée à 2 questions simultanées sur décision (Q13), sans calcul de marge (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:27`, `:50`) ; `docs/exploitation.md:113-116` renvoie aux « quotas » sans valeur. Les valeurs lues par cet audit (Service Quotas) font apparaître un mur concret : SCAL-F9 |
| SCAL-F2 | Low | dev et prod puisent dans les mêmes quotas du compte | Toujours ouvert, **désormais matérialisé** | Prod en service depuis le 2026-12-01 ; quotas par compte et région (Service Quotas `L-CCA5DF70`, `L-3E5722B2`) ; aucune mention dans ADR-0028 ni ADR-0099 |
| SCAL-F3 | Info | Saturation de l'aval : pas de métrique par cause | Toujours ouvert (reliquat Info) | Le BFF note toujours `reason: agent` pour tout 503 du Runtime (`src/rag_bff/handler.py:189-190`) ; la cause `throttled` n'est que dans les journaux du Runtime (`src/rag_app/errors.py:33`, `:61-62`) ; aucune métrique `UpstreamThrottled` (`infra/modules/observability/main.tf:56-66`). L'alarme `agentcore-throttles` couvre AgentCore, pas Bedrock (`infra/modules/observability/main.tf:359-395`) |
| SCAL-F4 | Low | La limite WAF par IP pénalise une audience derrière une adresse partagée | Toujours ouvert (aggravé à la marge) | `infra/modules/web-acl/main.tf:49-55` (agrégation `IP`, tous chemins) ; `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37` inchangé ; les nouveaux essais automatiques de la page sur 429 consomment aussi ce plafond (`web/app.js:98`, `:116-127`) |
| SCAL-F5 | Info | Limites applicatives et cycle de vie des sessions écrits en dur | Toujours ouvert | `RAG_MAX_*` en littéraux, `RAG_MAX_TOOL_CONCURRENCY` compris (`infra/layers/agent/main.tf:135-139`) ; `idle_session_timeout_s`/`max_lifetime_s` non passés par la couche (`infra/layers/agent/main.tf:101-142`) ; `rate_window_seconds` non exposé (`infra/layers/edge/main.tf:25-31`) |
| SCAL-F6 | Medium | Nombre de microVM du Runtime piloté par le client, sans borne ni surveillance | **Partiellement corrigé** (ramené à Low) | Surveillance ajoutée : `agentcore-sessions-high` (> 100 sessions/h) et `agentcore-throttles` (`infra/modules/observability/main.tf:359-395`, `:423-431`, `docs/adr/0095-alarmes-agentcore.md:20`, `:23`, `:29`), en service dans les deux environnements (`contexte/aws/alarmes.json`). Quota connu : 2 500 sessions actives, 25 nouvelles sessions/s (Service Quotas `L-3E5722B2`, `L-8EE2AEA2`). Reste : le BFF fabrique toujours une session neuve si l'en-tête manque (`src/rag_bff/handler.py:99-102`) ; la page aussi en navigation privée stricte (`web/app.js:144-145`) |
| SCAL-F7 | Low | Plafonds de concurrence chaînés mais non dérivés l'un de l'autre | **Partiellement corrigé** | Règle écrite et appliquée : outils = BFF × `RAG_MAX_TOOL_CONCURRENCY` (`docs/adr/0090-cycle-de-vie-agentcore-et-gains-rapides-de-l-audit.md:17`, `infra/envs/dev/tools/terraform.tfvars:4-7`, `infra/envs/prod/tools/terraform.tfvars:4-6`), passée au graphe (`src/rag_app/agent.py:151-152`). Reste : aucune validation (`infra/modules/bff/variables.tf:45-49`, `infra/layers/tools/variables.tf:23-27`), aucun contrôle automatique de la règle, pas d'alarme `Throttles` sur la Lambda d'outils (l'observabilité ne vise que le BFF : `infra/layers/observability/main.tf:63`), et la consigne d'exploitation « relever `reserved_concurrency` » ne cite pas les outils (`docs/exploitation.md:114`) |
| SCAL-F8 | Low | Relecture et effacement de la mémoire en O(n) sur toute la session | Toujours ouvert (renforcé par les quotas) | `src/rag_app/memory.py:32-46` et `:63-69` inchangés ; quotas lus : `DeleteEvent` 5/s par acteur et par session (`L-3462506D`), `ListEvents` 20/s par acteur et par session (`L-840626ED`) |

Bilan : 0 corrigé, 2 partiellement corrigés, 6 toujours ouverts, 0 sans objet. Un constat nouveau : SCAL-F9.

## Où sont les murs aujourd'hui (quotas lus le 2026-12-02)

| Ressource | Quota du compte (eu-west-3) | Ce que le projet en consomme au plafond actuel |
|---|---|---|
| Lambda, exécutions simultanées | 1 000 (991 non réservées) — `lambda get-account-settings` | 9 réservées (1 + 2 + 2 + 4) : marge très large |
| Claude Haiku 4.5, inférence inter-régions | **50 requêtes/min** (`L-CCA5DF70`), 5 M tokens/min (`L-58BE175A`) | 3 questions simultanées au plus (dev 1 + prod 2), de 1 à 4 appels au modèle chacune : **le premier mur** (SCAL-F9) |
| Titan Text Embeddings V2 | 600 requêtes/min (`L-26C560CE`) | une incorporation par recherche : marge large |
| ApplyGuardrail | 25 requêtes/s (`L-9072D6F0`), 25 unités de texte/s (`L-9807BAA2`) | une requête par question, ≤ 500 caractères (1 unité) : marge large |
| Runtime | 2 500 sessions actives (`L-3E5722B2`), 25 sessions neuves/s (`L-8EE2AEA2`), 1 000 appels/s plan de données (`L-46ED137C`) | borné par la réservation du BFF : marge large |
| Gateway | 2 000 appels d'outils/s (`L-A0D48779`, `L-8CAB3FF3`) | borné par la Lambda d'outils (4 en prod) |
| Memory | `ListEvents` 200/s et 20/s par session ; `CreateEvent` 200/s ; `DeleteEvent` 20/s et **5/s par session** | `forget` : SCAL-F8 |

**Ce qu'il faudrait changer pour monter en charge** (dans l'ordre) : (1) demander un relèvement du quota RPM de Haiku 4.5 ou séparer les environnements (SCAL-F9, SCAL-F2) ; (2) relever ensemble la réservation du BFF et celle des outils, avec la règle contrôlée (SCAL-F7) ; (3) relever ou réorienter la limite WAF (SCAL-F4) ; (4) borner la pagination de Memory (SCAL-F8). Le reste (Lambda, Runtime, Gateway, S3 Vectors, Guardrails) a une marge de deux ordres de grandeur.

**Choix de ne pas mettre de file SQS :** approprié. La question est synchrone (le visiteur attend la réponse, 25 s au plus), une file ajouterait un aller-retour de scrutation, un état de requête à stocker et ne ferait que différer un refus que le BFF exprime déjà proprement (429 de Lambda, 503 + `Retry-After`). La contre-pression par refus rapide est la bonne forme ici ; une file ne deviendrait utile que pour un mode asynchrone (réponse par notification), hors du besoin.

## Points forts

- **Calcul sans état à deux étages, inchangé** : BFF zip sans état (seuls deux clients boto3 construits une fois), Runtime sans donnée d'utilisateur, historique lu dans Memory. — _preuve : `src/rag_bff/handler.py:50-61`, `src/rag_bff/guardrail.py:27`, `:49-55`, `src/rag_app/memory.py:42-53`_
- **Élasticité gérée par session** : une microVM par session, créée à la demande, arrêtée après 300 s d'inactivité, 1 h au plus ; quotas du Runtime très au-dessus du besoin (2 500 sessions actives). — _preuve : `infra/modules/agent-runtime/main.tf:173-174`, `infra/modules/agent-runtime/variables.tf:58-68`, Service Quotas `L-3E5722B2`_
- **Plafonds d'outils alignés sur les questions simultanées** : `max_concurrency` du graphe = 2, Lambda d'outils = BFF × 2 dans chaque environnement (1 × 2 en dev, 2 × 2 en prod), règle écrite dans les tfvars et ADR-0090. — _preuve : `src/rag_app/agent.py:151-152`, `infra/layers/agent/main.tf:138-139`, `infra/envs/dev/tools/terraform.tfvars:4-7`, `infra/envs/prod/tools/terraform.tfvars:4-6`, `contexte/aws/lambda-concurrence.txt`_
- **Contre-pression en cascade, sans double coût** : WAF par IP ; contrôles gratuits du BFF ; filtre Guardrails à délais courts et sans nouvelle tentative, qui laisse passer en cas de panne ou de quota ; réservation du BFF ; aucune nouvelle tentative BFF → Runtime ; 503 + `Retry-After` sur limitation (60 s), coupe-circuit (3 600 s) ou délai (10 s). — _preuve : `src/rag_bff/handler.py:53-61`, `:81-96`, `:153-170`, `src/rag_bff/guardrail.py:49-55`, `:81-84`, `src/rag_app/errors.py:39`, `:61-62`_
- **Nouvel essai côté page, au bon endroit** : la page ne réessaie que sur 429 (refus de Lambda, fonction non exécutée : la question n'est ni posée ni payée deux fois), avec attentes croissantes (3, 6, 10 s) et compte à rebours ; jamais sur 403 (WAF) ni 503. — _preuve : `web/app.js:95-127`, `:184-186`_
- **Saturation d'AgentCore désormais surveillée** : `agentcore-throttles` (Runtime + Gateway) et `agentcore-sessions-high`, en service en dev et en prod. — _preuve : `infra/modules/observability/main.tf:359-395`, `:423-431`, `docs/adr/0095-alarmes-agentcore.md:17-29`, `contexte/aws/alarmes.json`_
- **Marge Lambda du compte large** : 1 000 exécutions, 991 non réservées après les 9 réservées du projet. — _preuve : `lambda get-account-settings` (eu-west-3, 2026-12-02)_
- **Plafonds paramétrés par environnement** : réservations du BFF et des outils en variables de couche ; la prod a pu passer à 2 sans changement de conception. — _preuve : `infra/layers/bff/variables.tf:17-21`, `infra/layers/tools/variables.tf:23-27`, `infra/envs/prod/bff/terraform.tfvars:4-5`, `docs/adr/0099-prod-agentcore-racines-et-promotion.md:24`, `:27`_

## Faiblesses / constats

### [Medium] SCAL-F9 — Le quota de 50 requêtes/min de Claude Haiku 4.5, partagé par dev, prod et les évaluations, est le premier mur et il est déjà à portée (nouveau)

- **Preuve :**
  - Service Quotas (lecture, eu-west-3, 2026-12-02) : `L-CCA5DF70` « Cross-region model inference requests per minute for Anthropic Claude Haiku 4.5 » = **50** ; `L-58BE175A` (tokens/min) = 5 000 000 ; quotas par compte et par région ;
  - le Runtime appelle Haiku 4.5 par le profil `eu.` enveloppé dans un profil d'application (`infra/layers/agent/main.tf:62-66`, `:130-131`) ; une question = recherche imposée puis 1 à 4 appels au modèle selon les outils (`src/rag_app/agent.py:124-136`, `RAG_MAX_GRAPH_STEPS = 10`, `infra/layers/agent/main.tf:137`) ;
  - au plafond actuel, 3 questions simultanées dans le compte (dev 1 + prod 2, `contexte/aws/lambda-concurrence.txt`) ; une question dure quelques secondes (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:50-53`) : 3 questions toutes les ~8 s à 2 appels chacune font déjà ~45 requêtes/min ; les évaluations du candidat en dev appellent le Runtime en dehors de la réservation du BFF (`infra/envs/dev/agent/terraform.tfvars:10-12`) ;
  - aucune trace de ce quota dans le dépôt (SCAL-F1) ; la limitation est bien traduite en 503 « réessayez dans une minute » (`src/rag_app/errors.py:61-62`) mais comptée avec les autres 503 (SCAL-F3).
- **Impact :** le système ne peut pas monter au-delà de quelques questions simultanées dans **tout le compte** sans relever ce quota : relever la réservation du BFF de prod à 4 ou 5 ferait refuser des questions en 503 dès un pic, et une campagne d'évaluation en dev peut déjà faire refuser la prod. Dégradation propre (503 + `Retry-After`), mais sans alarme dédiée.
- **Recommandation :** consigner ce quota dans un ADR de capacité (SCAL-F1) avec la formule « questions simultanées max ≈ 50 / (appels par question × questions par minute et par exécution) » à partir de `InputTokens`/`OutputTokens` déjà publiés ; demander un relèvement du quota avant tout relèvement de la réservation du BFF ; lancer les évaluations hors des démonstrations ; alarme sur les 503 `throttled` (SCAL-F3).
- **Solution alternative :** inférence **globale** inter-régions (quota distinct `L-9A11C666`) — Pour : quota séparé, plus de capacité. Contre : contraire à la décision de résidence européenne (ADR-0030), donc écartée sauf changement de cette décision. Autre option : un compte par environnement (quotas séparés) — Pour : la dev ne prive plus la prod. Contre : deuxième compte, IAM et budget à dupliquer. Effort M. Impact : 03-reliability +, 05-cost-optimization neutre.

### [Medium] SCAL-F1 — Quotas Bedrock et AgentCore non inventoriés dans le dépôt, pas de modèle de capacité ni d'essai de charge (toujours ouvert)

- **Preuve :** aucun ADR de capacité parmi ADR-0088 à ADR-0101 ; la prod a reçu 2 questions simultanées par décision (Q13), sans marge calculée (`docs/adr/0099-prod-agentcore-racines-et-promotion.md:27`, `:50`) ; `docs/exploitation.md:113-116` renvoie aux quotas sans valeur ; seul relevé d'usage : « au plus 30 sessions par heure » (`docs/adr/0095-alarmes-agentcore.md:11`) ; aucun essai de charge depuis la migration.
- **Impact :** le mur réel (SCAL-F9) n'était pas connu du projet ; un relèvement de plafond se ferait à l'aveugle.
- **Recommandation :** reprendre le tableau « Où sont les murs » ci-dessus dans un ADR, avec les codes de quota ; un court essai de charge plafonné en budget (une réservation relevée temporairement en dev) pour mesurer appels et tokens par question.
- **Solution alternative :** aucune nécessaire : il manque la donnée de capacité, pas un changement de conception.

### [Low] SCAL-F2 — dev et prod puisent dans les mêmes quotas du compte (toujours ouvert, désormais matérialisé)

- **Preuve :** prod en service depuis le 2026-12-01 ; quotas Bedrock et AgentCore par compte et région (Service Quotas) ; ADR-0028 ne traite que des permissions (`docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`, `:25`) ; les évaluations (une session neuve par question, `scripts/evaluate_agentcore.py:73-74`) visent dev dans le même compte.
- **Impact :** les réservations Lambda isolent le calcul, pas les requêtes au modèle ; le cas le plus probable est SCAL-F9.
- **Recommandation :** l'écrire dans ADR-0028 et l'ADR de capacité ; évaluations hors démonstrations.
- **Solution alternative :** aucune nécessaire à l'échelle actuelle (compte par environnement, cf. SCAL-F9).

### [Low] SCAL-F6 — Le nombre de microVM reste piloté par le client (partiellement corrigé)

- **Preuve :** session neuve fabriquée par le BFF si `x-session-id` manque ou est mal formé (`src/rag_bff/handler.py:99-102`) ; idem dans la page sans stockage (`web/app.js:144-145`) ; chaque session vit 300 s après sa dernière requête (`infra/modules/agent-runtime/variables.tf:58-62`). Corrigé : alarmes `agentcore-sessions-high` et `agentcore-throttles` (`infra/modules/observability/main.tf:359-395`, `:423-431`) ; quota connu, 2 500 sessions actives (`L-3E5722B2`).
- **Impact :** à la réservation actuelle (2 en prod), même un client qui omet l'en-tête n'ouvre que quelques centaines de sessions par fenêtre de 5 min, loin des 2 500 : le risque devient un risque de coût (renvoi 05) plus que de capacité, d'où la baisse à Low.
- **Recommandation :** refuser `/api/ask` sans `x-session-id` valide (400, comme `/api/forget`, `src/rag_bff/handler.py:114-119`) ; garder un identifiant en mémoire de la page quand le stockage manque.
- **Solution alternative :** aucune nécessaire (session émise et signée par le BFF reste possible, effort M).

### [Low] SCAL-F7 — Plafonds chaînés : règle écrite, mais ni validée ni surveillée (partiellement corrigé)

- **Preuve :** règle et alignement : `docs/adr/0090-cycle-de-vie-agentcore-et-gains-rapides-de-l-audit.md:17`, `infra/envs/prod/tools/terraform.tfvars:4-6`, `src/rag_app/agent.py:151-152`. Reste : pas de validation `>= 1` ou `null` (`infra/modules/bff/variables.tf:45-49`, `infra/modules/rag-tools/variables.tf:40-44`) ; `RAG_MAX_TOOL_CONCURRENCY` littéral commun aux deux environnements (`infra/layers/agent/main.tf:139`) ; aucune alarme `Throttles` sur la Lambda d'outils (observabilité branchée sur le seul BFF, `infra/layers/observability/main.tf:63`) ; consigne « relever `reserved_concurrency` » sans mention des outils (`docs/exploitation.md:114`) ; en dev, l'évaluation du candidat appelle le Runtime hors de la réservation du BFF (`infra/envs/dev/agent/terraform.tfvars:10-12`) et partage les 2 exécutions d'outils.
- **Impact :** un relèvement du BFF seul recrée le goulot caché (refus des outils → 503 de toute la question), sans alerte ; une valeur 0 couperait l'API sans erreur de plan.
- **Recommandation :** contrôle « outils ≥ BFF × `RAG_MAX_TOOL_CONCURRENCY` » dans `scripts/check_layer_identity.py` (lecture des tfvars) ; validations ; alarme `Throttles` des outils ; compléter `docs/exploitation.md:114`.
- **Solution alternative :** aucune nécessaire.

### [Low] SCAL-F4 — La limite WAF par IP pénalise une audience partagée (toujours ouvert)

- **Preuve :** `infra/modules/web-acl/main.tf:49-55` (30 requêtes, 300 s, agrégation `IP`, tous chemins) ; `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37` (« ~27 questions par IP ») ; la page peut désormais envoyer jusqu'à 4 requêtes pour une question en cas de 429 (`web/app.js:98`, `:116-127`), et « Nouvelle conversation » en coûte une (`web/app.js:195-205`).
- **Impact :** une classe ou un NAT partage le plafond ; aux heures chargées, les essais automatiques rapprochent l'IP du blocage (403, sans nouvel essai). Les attentes fixes, sans gigue, synchronisent aussi les nouveaux essais de visiteurs refusés en même temps (effet mineur à 1 ou 2 exécutions).
- **Recommandation :** documenter l'effet de groupe et des essais dans ADR-0051 ; ajouter une gigue aléatoire aux attentes ; si l'audience croît, relever `rate_limit`, limiter la règle à `/api/` (forfait Pro) ou changer de clé d'agrégation.
- **Solution alternative :** aucune nécessaire tant que la démo reste confidentielle.

### [Low] SCAL-F8 — Relecture et effacement de la mémoire en O(n) sur toute la session (toujours ouvert)

- **Preuve :** pagination complète puis filtre côté client (`src/rag_app/memory.py:32-46`) ; effacement événement par événement (`src/rag_app/memory.py:63-69`) ; événements gardés 7 jours (`infra/layers/agent/main.tf:98`) ; quota `DeleteEvent` **5/s par session** (`L-3462506D`) et `ListEvents` 20/s par session (`L-840626ED`) ; délai de lecture du BFF = délai de la Lambda − 8 s avec le filtre (`infra/modules/bff/main.tf:125`).
- **Impact :** une session longue (onglet laissé ouvert, client scripté) alourdit chaque question ; au-delà d'environ 100 événements, `forget` ne peut pas finir sous le délai du BFF, même sans limitation.
- **Recommandation :** arrêter la pagination à la sortie de la fenêtre ou à `max_turns` si l'ordre de `ListEvents` le permet, sinon plafonner les pages ; `forget` par lots bornés ou asynchrone ; nouvelle session côté page après 1 h d'inactivité.
- **Solution alternative :** aucune nécessaire.

### [Info] SCAL-F3 — Saturation de l'aval : pas de métrique par cause (toujours ouvert)

- **Preuve :** `src/rag_bff/handler.py:189-190` (`reason: agent`) ; `src/rag_app/errors.py:33`, `:61-62` (cause `throttled` dans les journaux du Runtime seulement) ; filtres de métrique `infra/modules/observability/main.tf:56-66`.
- **Impact :** faible, mais c'est précisément le signal de SCAL-F9.
- **Recommandation :** filtre `UpstreamThrottled` sur les journaux du Runtime et alarme. Renvoi : 01.
- **Solution alternative :** aucune nécessaire.

### [Info] SCAL-F5 — Limites applicatives et cycle de vie des sessions écrits en dur (toujours ouvert)

- **Preuve :** `infra/layers/agent/main.tf:135-139` ; `infra/layers/agent/main.tf:101-142` (cycle de vie non passé) ; `infra/layers/edge/main.tf:25-31`.
- **Impact :** faible ; régler ces valeurs par environnement oblige à modifier le module de couche.
- **Recommandation :** variables de couche, valeurs actuelles par défaut.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SCAL-01 | Calcul sans état permettant la scalabilité horizontale | Met | `src/rag_bff/handler.py:50-61`, `src/rag_bff/guardrail.py:49-55`, `src/rag_app/memory.py:42-53` |
| SCAL-02 | Auto-scaling / élasticité à la demande | Met | `infra/modules/agent-runtime/main.tf:173-174`, `infra/modules/agent-runtime/variables.tf:58-68`, `contexte/aws/lambda-concurrence.txt` |
| SCAL-03 | La couche de données monte en charge (à la demande) | Met | S3 Vectors et Memory gérés (`infra/layers/agent/main.tf:95-99`) ; quotas Memory et embedding très au-dessus du besoin (`L-C4725965`, `L-59AF2B24`, `L-26C560CE`) |
| SCAL-04 | Pas de goulot singleton sur le chemin critique | Met | Aucun verrou ni ressource partagée (`src/rag_bff/handler.py:122-194`) ; plafonds délibérés ; outils alignés (`src/rag_app/agent.py:151-152`) ; mur de quota au niveau du compte : SCAL-F9 (noté en SCAL-09) |
| SCAL-05 | Contre-pression, limitation de débit, file sous pic | Met | `infra/modules/web-acl/main.tf:41-62`, `src/rag_bff/handler.py:153-170`, `web/app.js:95-127`, `src/rag_app/errors.py:61-62` ; pas de file : approprié pour un appel synchrone |
| SCAL-06 | Clés de partition sans point chaud | Partial | Bonne cardinalité par construction (`web/app.js:136-147`) ; clé choisie par le client sans contrôle (`src/rag_bff/handler.py:99-102`) : SCAL-F6, SCAL-F8 |
| SCAL-07 | Sessions sans état (externalisées) | Met | `src/rag_app/memory.py:25-69` |
| SCAL-08 | Limites de concurrence et protection de l'aval | Met | `contexte/aws/lambda-concurrence.txt`, `src/rag_app/agent.py:151-152`, `src/rag_bff/handler.py:53-61`, `src/rag_bff/guardrail.py:49-55`, `infra/layers/agent/main.tf:135-139` |
| SCAL-09 | Limites et quotas compris, marge disponible | Partial | Lambda : marge large (`lambda get-account-settings`) ; quotas AgentCore et Bedrock absents du dépôt (SCAL-F1) ; RPM Haiku 4.5 à 50, à portée des plafonds actuels (SCAL-F9) |
| SCAL-10 | Essai de charge / modèle de capacité au-delà de l'usage actuel | Missing | Aucun essai ni modèle depuis la migration (SCAL-F1) |
| SCAL-11 | Pas de croissance mémoire non bornée ni d'état par instance bloquant | Met | `src/rag_app/memory.py:42-53` (5 échanges relus) ; coût de lecture linéaire : SCAL-F8 |

Calcul : poids applicables = 12,5 (aucun N/A) ; crédits = 1,5 × 4 + 1 (05) + 0,5 (06) + 1 (07) + 1 (08) + 0,5 (09) + 0 (10) + 1 (11) = 11,0 → **88/100**, maturité 4.

Écart avec le 2026-10-23 (88) : nul. Les gains (outils alignés, alarmes AgentCore, nouvel essai de la page, prod en service à 2) consolident des critères déjà `Met` ; SCAL-09 reste `Partial`, désormais pour une raison concrète (SCAL-F9), et SCAL-10 reste `Missing`.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | ADR de capacité : quotas lus (tableau ci-dessus), formule de concurrence max ; demander un relèvement du RPM de Haiku 4.5 avant tout relèvement du BFF ; évaluations hors démonstrations (SCAL-F9, SCAL-F1, SCAL-F2) | S |
| P1 | Métrique et alarme `UpstreamThrottled` sur les journaux du Runtime (SCAL-F3, signal de SCAL-F9) | S |
| P2 | Contrôle « outils ≥ BFF × `RAG_MAX_TOOL_CONCURRENCY` », validations des réservations, alarme `Throttles` des outils, consigne d'exploitation complétée (SCAL-F7) | S |
| P2 | Pagination de Memory bornée à la fenêtre ; `forget` par lots ou asynchrone (SCAL-F8) | S |
| P2 | Essai de charge court et plafonné en budget (SCAL-10) | M |
| P3 | Refuser `/api/ask` sans `x-session-id` valide (SCAL-F6) ; gigue des nouveaux essais de la page et effet de groupe dans ADR-0051 (SCAL-F4) | S |
| P3 | Variables de couche pour `RAG_MAX_*`, cycle de vie des sessions et `rate_window_seconds` (SCAL-F5) | S |

## Notes et hypothèses

- **AWS en direct** : `service-quotas list-service-quotas` (bedrock, bedrock-agentcore) et `lambda get-account-settings` lus le 2026-12-02 ; la session SSO a expiré ensuite (`Token has expired`) : règle de débit du WAF et cycle de vie du Runtime pris dans le dépôt, alarmes et réservations dans l'instantané `contexte/aws/` (`alarmes.json`, `lambda-concurrence.txt`).
- **Hypothèse de calcul (SCAL-F9)** : 1 à 4 appels au modèle par question, durée de quelques secondes ; l'ordre de grandeur (dizaines de requêtes/min pour 3 questions simultanées) suffit à la conclusion, la valeur exacte demande l'essai de charge.
- **Plafonds délibérés** non comptés comme défauts : BFF 1/2, outils 2/4, WAF 30/5 min, inactivité 300 s, filtre en détection, résidence européenne (ADR-0030), compte unique.
- **Pas de double comptage** : latence et démarrage à froid → 04 ; coût des sessions éphémères → 05 ; abus anonyme → 02 ; alarmes → 01.
- Confiance moyenne : conception vérifiée dans le code, l'IaC et les quotas réels ; capacité réelle non mesurée (pas d'essai de charge).
