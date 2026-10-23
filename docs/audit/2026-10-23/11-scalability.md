# Scalabilité (montée en charge) — Audit

**Score :** 88/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-21) :** 91/100 → **actuel :** 88/100

## Charte et périmètre

Cette dimension évalue la capacité du système à absorber une hausse de charge, de données ou d'utilisateurs : scalabilité horizontale, absence d'état, élasticité, partitionnement, absence de goulot, gestion de la charge (contre-pression), quotas et marge.

**Hors périmètre (renvois) :** efficacité par requête, démarrage à froid, latence → **04-performance-efficiency** ; reprise sur panne, redondance → **03-reliability** ; couplage lâche → **10-decoupling** ; alarmes et métriques → **01-operational-excellence** ; abus d'un visiteur anonyme → **02-security** (SEC-F5).

**Cadrage voulu (inchangé) :** la démo publique est **volontairement plafonnée** par une défense en profondeur documentée (ADR-0026 : WAF 30 requêtes/IP/5 min ; 1 exécution réservée pour la fonction publique en dev ; limites dans le code ; budget et coupe-circuit). Ces plafonds ne sont pas comptés comme des défauts. La question reste : *si l'on relevait ces plafonds, le système monterait-il en charge, et sait-on où est le prochain mur ?*

**Ce qui a changé depuis le 2026-10-21 :** la migration vers AgentCore (ADR-0070 à ADR-0087) remplace la Lambda d'agent par une chaîne CloudFront + WAF → **BFF** (Lambda zip, concurrence réservée 1 en dev) → **AgentCore Runtime** (une microVM par session) → **Gateway** (MCP, Cedar) → **Lambda d'outils** (réservée à 2) → S3 Vectors ; la conversation est externalisée dans **AgentCore Memory**. Seul dev est déployé ; prod n'a aucune couche (reconstruction en P8.14) ; Bedrock est suspendu (aucune mesure avec modèle possible) ; l'ancienne Lambda reste dans le dépôt jusqu'à P8.14 mais n'est plus sur le chemin public (`infra/envs/dev/edge/terraform.tfvars:4-5`).

Mode statique (aucun appel AWS) : les valeurs des quotas du compte (Bedrock, AgentCore) n'ont pas pu être lues.

## Différentiel avec le 2026-10-21

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| SCAL-F1 | Medium | Quotas Bedrock non inventoriés, pas de modèle de capacité ni d'essai de charge au-delà du plafond | Toujours ouvert (élargi aux quotas AgentCore) | Aucun quota Bedrock ni AgentCore dans les ADR 0070-0087 (seule mention : `docs/adr/0082-le-bff-devant-le-runtime.md:20`, la traduction d'une erreur de quota en 503) ; seul le quota Lambda est documenté (`docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:11-16`) ; P8.11 ne prévoit ni capacité ni essai de charge (`docs/roadmap-agentcore.md:103-106`) |
| SCAL-F2 | Low | dev et prod puiseront dans les mêmes quotas Bedrock du compte | Toujours ouvert (non matérialisé tant que prod est vide) | `docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`, `:25` (risque de permissions seulement) ; les quotas AgentCore (sessions du Runtime, Memory, Gateway) sont eux aussi au niveau du compte et de la région |
| SCAL-F3 | Low | Saturation de Bedrock non distinguée : 500 générique, reprises implicites, pas de métrique dédiée | Partiellement corrigé (reliquat ramené à Info) | 503 + `Retry-After` sur `ThrottlingException`/`ServiceQuotaExceededException` : `src/rag_app/errors.py:39-62` ; reprises explicites : `src/rag_app/providers.py:13-23`, `src/rag_app/config.py:38-40` ; quota du Runtime → 503 au BFF : `src/rag_bff/handler.py:34-35`, `:137-143` ; métrique et alarme `UpstreamUnavailable` : `infra/modules/observability/main.tf:60`, `:123-137`. Reste : pas de métrique par cause, et le BFF agrège tout en `reason: agent` (`src/rag_bff/handler.py:168-169`, `docs/adr/0083-la-facade-publique-sur-agentcore.md:27`) |
| SCAL-F4 | Low | La limite WAF par IP pénaliserait une audience derrière une adresse partagée | Toujours ouvert | `infra/modules/web-acl/main.tf:49-55` (agrégation `IP`, tous chemins) ; `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37` (seul effet noté : ~27 questions par IP) |
| SCAL-F5 | Info | Limites applicatives écrites en dur dans la couche dev | Partiellement corrigé | Désormais dans le module de couche partagé dev/prod (ADR-0063) : `infra/layers/agent/main.tf:114-116`, donc plus de divergence possible entre environnements ; mais toujours des littéraux, `idle_session_timeout_s`/`max_lifetime_s` ne sont pas exposés par la couche (`infra/layers/agent/main.tf:85-120` ; défauts dans `infra/modules/agent-runtime/variables.tf:58-68`) et `rate_window_seconds` ne l'est toujours pas (`infra/layers/edge/main.tf:25-31`) |

Bilan : 0 corrigé, 2 partiellement corrigés, 3 toujours ouverts, 0 sans objet. Trois constats nouveaux, tous liés à la migration : SCAL-F6, SCAL-F7, SCAL-F8.

## Ce que la migration AgentCore apporte à la montée en charge

- **Une microVM par session du Runtime** : l'unité d'élasticité devient la session. AgentCore crée une microVM à la première invocation d'une session, l'arrête après 300 s d'inactivité et au plus 1 h (`infra/modules/agent-runtime/main.tf:171-175`, `infra/modules/agent-runtime/variables.tf:58-68`, `docs/adr/0080-l-agent-sur-agentcore-runtime.md:17`). Rien à provisionner, rien au repos (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:50`). Contrepartie : le nombre de microVM vivantes = le nombre de sessions distinctes vues dans les 5 dernières minutes, et c'est le **client** qui choisit l'identifiant (SCAL-F6).
- **Aucun état local** : le processus ne garde que le graphe compilé et deux clients, reconstructibles (`src/rag_app/handler.py:38-55`, `src/rag_app/runtime.py:37-44`) ; la conversation n'est jamais en mémoire du processus (option écartée, `docs/adr/0084-memoire-courte-de-la-conversation.md:37`).
- **État de session externalisé dans AgentCore Memory** : événements par session, relus sur 1 h et 5 échanges au plus (`src/rag_app/memory.py:25-53`, `src/rag_app/config.py:57-59`) ; une panne de la mémoire n'empêche pas de répondre (`src/rag_app/runtime.py:70-80`). Coût de lecture linéaire en la taille de la session : SCAL-F8.
- **Concurrence réservée du BFF (dev = 1)** : `infra/envs/dev/bff/terraform.tfvars:4-6`, `infra/modules/bff/main.tf:106-107`. C'est désormais **le** plafond du chemin public : il borne les questions simultanées, donc le nombre de microVM réveillées en même temps, la Gateway et la Lambda d'outils (réservée à 2, `infra/envs/dev/tools/terraform.tfvars:4-5`). Plafonds chaînés mais non dérivés l'un de l'autre : SCAL-F7.
- **WAF par débit** : inchangé (`infra/modules/web-acl/main.tf:41-62`) ; il borne aussi, indirectement, le nombre de sessions qu'une IP peut ouvrir (30 par 5 min).
- **Quotas AgentCore (Runtime, Gateway, Memory)** : nouveaux murs au niveau du compte, **ni inventoriés ni surveillés** (SCAL-F1 élargi, SCAL-F6). Le BFF sait en revanche traduire un refus de quota du Runtime en 503 + `Retry-After: 60` (`src/rag_bff/handler.py:137-143`).

## Points forts

- **Calcul sans état à deux étages** : le BFF est une Lambda zip sans dépendance ni état, à froid en 0,3 s (`src/rag_bff/handler.py:42-53`, `docs/adr/0082-le-bff-devant-le-runtime.md:34`) ; dans le Runtime, le processus ne garde que des objets en lecture seule reconstruits au démarrage (`src/rag_app/handler.py:38-55`, `src/rag_app/runtime.py:37-44`). N'importe quelle microVM peut servir n'importe quelle session : l'historique vient de Memory. — _preuve : `src/rag_app/runtime.py:68-75`, `docs/adr/0084-memoire-courte-de-la-conversation.md:37`_
- **Élasticité gérée par session, sans capacité à provisionner** : microVM créée à la demande, arrêtée après 300 s d'inactivité (au lieu de 900 s par défaut chez AWS) ; démarrage ~1 s, ~5 s vu de l'appelant ; la session réutilise sa microVM chaude (4,4 s puis 0,8 s). — _preuve : `infra/modules/agent-runtime/main.tf:171-175`, `infra/modules/agent-runtime/variables.tf:58-68`, `docs/adr/0080-l-agent-sur-agentcore-runtime.md:50-53`, `docs/adr/0083-la-facade-publique-sur-agentcore.md:28`_
- **Contre-pression en cascade, sans coût pour l'aval** : WAF par IP ; contrôles gratuits du BFF avant tout réveil du Runtime (« un corps invalide coûte une Lambda de 0,2 s, jamais une microVM ») ; concurrence réservée du BFF (refus immédiat au-delà) ; **aucune nouvelle tentative** du BFF vers le Runtime (une question n'est jamais posée deux fois au modèle) ; refus de quota du Runtime ou de Bedrock → 503 + `Retry-After`. — _preuve : `infra/modules/web-acl/main.tf:41-62`, `src/rag_bff/handler.py:73-88`, `src/rag_bff/handler.py:45-53`, `src/rag_bff/handler.py:137-143`, `src/rag_app/errors.py:39-62`, `docs/adr/0082-le-bff-devant-le-runtime.md:53`_
- **Délais et reprises explicites et bornés à chaque saut** : BFF → Runtime (lecture = délai de la Lambda − 5 s, une tentative) ; agent → Bedrock, Memory (3 s / 10 s, 2 tentatives, mode standard) ; agent → Gateway (10 s × 2) ; outils → S3 Vectors et Bedrock (mêmes réglages). — _preuve : `infra/modules/bff/main.tf:113`, `src/rag_app/providers.py:13-23`, `src/rag_app/memory.py:78-81`, `src/rag_app/gateway.py:148-149`, `src/rag_tools/handler.py:35-36`_
- **Coût par question borné, contexte compris** : 800 tokens de sortie explicites, 10 étapes de graphe, 500 caractères ; l'historique relu est limité à 1 h et 5 échanges, ce qui borne la croissance des tokens d'entrée avec la longueur de la conversation. — _preuve : `infra/layers/agent/main.tf:114-116`, `src/rag_app/config.py:57-59`, `src/rag_app/memory.py:29-30`, `src/rag_app/memory.py:44-46`_
- **Services gérés sur tout le chemin de données** : S3 Vectors inchangé, Memory et Gateway sans capacité à provisionner ; outils sortis de l'agent dans une Lambda dédiée, plafonnée séparément. — _preuve : `infra/layers/agent/main.tf:79-83`, `infra/modules/rag-tools/main.tf:114-115`, `docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md:31`_
- **Dégradation maîtrisée de l'état externalisé** : si Memory sature ou tombe, l'agent répond sans contexte au lieu d'échouer ; seul `forget` renvoie 503. — _preuve : `src/rag_app/runtime.py:47-57`, `src/rag_app/runtime.py:70-80`_
- **Plafond de capacité paramétré** : la concurrence réservée du BFF et celle des outils sont des variables de couche fixées par environnement ; les relever ne demande aucun changement de conception. — _preuve : `infra/layers/bff/variables.tf:17-21`, `infra/layers/tools/variables.tf:23-27`, `infra/envs/dev/bff/terraform.tfvars:6`_

## Faiblesses / constats

### [Medium] SCAL-F1 — Quotas Bedrock et AgentCore non inventoriés, pas de modèle de capacité ni d'essai de charge au-delà du plafond (toujours ouvert, élargi)

- **Preuve :**
  - aucun quota Bedrock (TPM, RPM, tokens par jour) ni AgentCore (sessions actives du Runtime, débit d'`InvokeAgentRuntime`, d'`InvokeGateway`, de `CreateEvent`/`ListEvents` de Memory) n'est consigné : les ADR 0070-0087 ne mentionnent un quota qu'au titre de sa traduction en 503 (`docs/adr/0082-le-bff-devant-le-runtime.md:20`) ; seul le quota Lambda est documenté (`docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:11-16`) ;
  - P8.11 (FinOps) mesure le coût par question, pas la capacité (`docs/roadmap-agentcore.md:103-106`) ; P8.14 promeut en prod sans capacité ni essai de charge dans son périmètre (`docs/roadmap-agentcore.md:118-121`) ;
  - le coût en tokens d'une question n'est pas modélisé en pire cas : jusqu'à 10 étapes (`infra/layers/agent/main.tf:116`), chaque appel réservant « entrée + 800 » (`infra/layers/agent/main.tf:114`), entrée désormais gonflée par 5 échanges d'historique (`src/rag_app/config.py:59`) ;
  - essais de concurrence limités au plafond actuel (`APPRENTISSAGE.md:3794-3801`) ; aucun essai depuis la migration.
- **Impact :** si l'on relève la concurrence du BFF, le prochain mur peut être le quota TPM de Claude Haiku via `eu.`, le quota de sessions actives du Runtime ou le débit de Memory ; aucun n'est connu pour ce compte récent. On ne sait pas dire combien de questions simultanées le compte peut servir, ni fixer la réservation de prod (P8.14) avec une marge.
- **Recommandation :** (1) Dès le retour de Bedrock, relever dans Service Quotas (lecture seule, `eu-west-3`) les quotas Bedrock « Cross-Region » du modèle et de l'embedding, et ceux d'AgentCore (Runtime, Gateway, Memory), puis les consigner dans un ADR de capacité. (2) Formule de concurrence maximale à partir des métriques `InputTokens`/`OutputTokens` déjà publiées (`infra/modules/observability/main.tf:61-62`). (3) Fixer la réservation du BFF de prod sous le plus bas des murs. (4) Court essai de charge plafonné en budget sur une réservation relevée temporairement. À intégrer à P8.14.
- **Solution alternative :** aucune nécessaire : il manque la donnée de capacité, pas un changement de conception.

### [Medium] SCAL-F6 — Le nombre de microVM du Runtime est piloté par le client, sans borne ni surveillance côté serveur (nouveau)

- **Preuve :**
  - l'identifiant de session vient de l'en-tête `x-session-id`, accepté s'il a la bonne forme (`src/rag_bff/handler.py:30-32`, `src/rag_bff/handler.py:91-94`) ; s'il manque ou est mal formé, le BFF **fabrique une session neuve à chaque requête** (`src/rag_bff/handler.py:94`) ; la page fait de même en navigation privée stricte (`web/app.js:96`) ; le script d'évaluation ouvre une session par question (`scripts/evaluate_agentcore.py:72-73`) ;
  - chaque session distincte = une microVM, vivante jusqu'à 300 s après sa dernière requête (`infra/modules/agent-runtime/main.tf:171-175`, `infra/modules/agent-runtime/variables.tf:58-62`) ;
  - aucune métrique ni alarme sur les sessions actives ou les refus du Runtime : l'observabilité ne regarde que la Lambda publique et les journaux (`infra/modules/observability/main.tf:56-62`, `infra/modules/observability/main.tf:141-155`) ; le quota de sessions actives n'est pas connu (SCAL-F1).
- **Impact :** le nombre de microVM vivantes n'est borné que par le débit du BFF × 300 s. Aujourd'hui, la réservation de 1 et le WAF (30 sessions par IP sur 5 min) le contiennent ; mais un client qui varie l'en-tête depuis plusieurs IP, ou qui l'omet, multiplie les microVM (et les démarrages à froid de ~5 s, `docs/adr/0080-l-agent-sur-agentcore-runtime.md:53`). Dès que la réservation sera relevée, ces sessions éphémères peuvent consommer le quota de sessions actives du compte : les visiteurs légitimes recevraient alors des 503 « quota » sans que rien ne l'annonce. À l'inverse, un identifiant fixe concentre la charge sur une seule microVM et une seule session Memory (SCAL-F8). Renvoi : 02-security (SEC-F5, abus d'un visiteur anonyme), 05-cost-optimization (facturation tant que la microVM vit).
- **Recommandation :** (1) Refuser `POST /api/ask` sans `x-session-id` valide (400, comme `/api/forget`, `src/rag_bff/handler.py:106-111`) plutôt que d'ouvrir une session neuve par requête ; le cas « navigation privée » de la page peut garder un identifiant en mémoire de la page. (2) Inventorier le quota de sessions actives (SCAL-F1) et ajouter une alarme sur les métriques de sessions et de refus publiées par AgentCore pour le Runtime. (3) Envisager un délai d'inactivité plus court (60-120 s, borne basse : `infra/modules/agent-runtime/variables.tf:59`) si les sessions éphémères dominent. (4) Écrire dans ADR-0083 la règle « une session = une microVM, choisie par le client ».
- **Solution alternative :** faire **émettre la session par le BFF** (identifiant signé HMAC renvoyé à la page, vérifié à chaque appel) : le serveur maîtrise la cardinalité et peut plafonner les nouvelles sessions par fenêtre. Pour : plus de sessions arbitraires ni d'identifiant fixe imposé par un tiers. Contre : un secret de signature à gérer (le projet n'a aucun secret pour AgentCore), une réponse de plus à transporter dans la page. Effort M. Impact : 02-security +, 05-cost-optimization +.

### [Low] SCAL-F2 — dev et prod puiseront dans les mêmes quotas du compte (toujours ouvert)

- **Preuve :** un compte pour deux environnements, risque de permissions seulement (`docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`, `:25`) ; s'y ajoutent maintenant les quotas AgentCore, eux aussi par compte et par région ; les évaluations (`scripts/evaluate_agentcore.py:3`, une session et des appels au juge par question) et le testeur visent dev dans le même compte.
- **Impact :** les réservations Lambda isolent la concurrence de calcul de chaque environnement, pas les tokens Bedrock ni les sessions du Runtime. Une campagne d'évaluation en dev pourra faire refuser la prod. Non matérialisé tant que prod est vide (P8.14).
- **Recommandation :** l'écrire dans l'ADR de capacité (SCAL-F1) et dans ADR-0028 ; lancer les évaluations hors des démonstrations ; à terme, un compte par environnement (déjà rendu possible par le paramétrage).
- **Solution alternative :** aucune nécessaire à l'échelle actuelle.

### [Low] SCAL-F4 — La limite WAF par IP pénaliserait une audience derrière une adresse partagée (toujours ouvert)

- **Preuve :** agrégation par `IP`, tous chemins (`infra/modules/web-acl/main.tf:49-55`) ; ~27 questions par IP sur 5 min (`docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37`) ; l'effet sur un groupe n'est toujours pas documenté.
- **Impact :** une classe, une entreprise derrière un NAT ou un CGNAT mobile partagent le plafond. Avec la mémoire de conversation, les questions de suivi rapprochent un visiteur actif de la limite.
- **Recommandation :** documenter la conséquence dans ADR-0051 ; si l'audience croît, relever `rate_limit` (variable), restreindre la limite à `/api/` (forfait Pro) ou changer de clé d'agrégation.
- **Solution alternative :** aucune nécessaire tant que la démo reste confidentielle.

### [Low] SCAL-F7 — Plafonds de concurrence chaînés mais non dérivés l'un de l'autre (nouveau)

- **Preuve :** BFF réservé à 1 (`infra/envs/dev/bff/terraform.tfvars:6`), outils réservés à 2 avec pour justification « l'agent appelle ses outils l'un après l'autre » (`infra/envs/dev/tools/terraform.tfvars:4-5`) : vrai par question, faux pour N questions simultanées ; aucune contrainte entre les deux couches (`infra/layers/bff/variables.tf:17-21`, `infra/layers/tools/variables.tf:23-27`) ; la variable du BFF n'a pas de validation (`infra/modules/bff/variables.tf:45-49`), alors que l'ancien module la validait (≥ 1, constat du 2026-10-21) : 0 couperait toute l'API sans alerte de plan.
- **Impact :** relever la réservation du BFF au-delà de 2 sans toucher aux outils crée un goulot caché : les appels d'outils en trop sont refusés par Lambda, la Gateway répond en erreur, l'agent renvoie 503 (`src/rag_app/gateway.py:120-121`, `src/rag_app/errors.py:69-71`). Le testeur et l'évaluation consomment la même réserve d'outils.
- **Recommandation :** documenter la règle « outils ≥ BFF + marge » (et la vérifier dans `scripts/check_layer_identity.py` ou par une validation croisée lue dans le contrat SSM du BFF) ; ajouter une validation `>= 1` ou `null` à `reserved_concurrency` du BFF et des outils ; alarme `Throttles` sur la Lambda d'outils.
- **Solution alternative :** aucune nécessaire.

### [Low] SCAL-F8 — Relecture et effacement de la mémoire en O(n) sur toute la session (nouveau)

- **Preuve :** `history` parcourt **toutes** les pages d'événements de la session (100 par page) puis filtre la dernière heure côté client (`src/rag_app/memory.py:32-40`, `src/rag_app/memory.py:42-46`) ; AWS conserve les événements 7 jours (`infra/layers/agent/main.tf:82`) ; `forget` efface les événements un par un, de façon synchrone (`src/rag_app/memory.py:63-69`), sous le délai de lecture du BFF (25 s, `infra/modules/bff/main.tf:113`).
- **Impact :** le coût d'une question (appels `ListEvents`, latence, mémoire du processus) croît avec l'ancienneté de la session et non avec la fenêtre utile d'1 h. Négligeable pour un onglet normal ; mais un identifiant réutilisé longtemps (onglet laissé ouvert, client scripté, SCAL-F6) alourdit chaque question et peut faire dépasser 25 s à `forget`.
- **Recommandation :** arrêter la pagination dès que les événements sortent de la fenêtre ou que `max_turns` est atteint (si l'ordre de `ListEvents` le permet, à vérifier dans la documentation), sinon plafonner le nombre de pages ; faire changer de session à la page après 1 h d'inactivité ; borner `forget` (lots, ou effacement asynchrone avec réponse immédiate).
- **Solution alternative :** aucune nécessaire.

### [Info] SCAL-F3 — Saturation de l'aval : reliquat de métrique par cause (partiellement corrigé)

- **Preuve :** corrigé : 503 + `Retry-After` (`src/rag_app/errors.py:39-62`), reprises explicites (`src/rag_app/providers.py:13-23`), alarme `UpstreamUnavailable` (`infra/modules/observability/main.tf:123-137`). Reste : une seule métrique toutes causes (`infra/modules/observability/main.tf:60`), comptée sur les journaux du BFF qui notent `reason: agent` pour tout 503 du Runtime (`src/rag_bff/handler.py:168-169`, `docs/adr/0083-la-facade-publique-sur-agentcore.md:27`) ; la cause (`throttled`, `paused`…) n'est que dans les journaux du Runtime (`src/rag_app/handler.py:173-174`).
- **Impact :** faible : une saturation par quota ne se distingue d'une pause du coupe-circuit qu'en lisant les journaux.
- **Recommandation :** filtre de métrique `UpstreamThrottled` sur les journaux du Runtime (`reason = "throttled"`). Renvoi : 01-operational-excellence.
- **Solution alternative :** aucune nécessaire.

### [Info] SCAL-F5 — Limites applicatives et cycle de vie des sessions écrits en dur (partiellement corrigé)

- **Preuve :** `RAG_MAX_*` en littéraux dans le module de couche (`infra/layers/agent/main.tf:114-116`) ; `idle_session_timeout_s` et `max_lifetime_s` non exposés par la couche (`infra/layers/agent/main.tf:85-120`) ; `rate_window_seconds` non exposé (`infra/layers/edge/main.tf:25-31`).
- **Impact :** faible. Le modèle de couche (ADR-0063) supprime le risque de divergence dev/prod ; mais régler ces valeurs par environnement oblige à modifier le module.
- **Recommandation :** les exposer comme variables de couche, valeurs actuelles par défaut.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SCAL-01 | Calcul sans état permettant la scalabilité horizontale | Met | `src/rag_bff/handler.py:42-53`, `src/rag_app/handler.py:38-55`, `src/rag_app/runtime.py:37-44`, `src/rag_app/runtime.py:68-75` |
| SCAL-02 | Auto-scaling / élasticité à la demande | Met | `infra/modules/agent-runtime/main.tf:171-175`, `docs/adr/0080-l-agent-sur-agentcore-runtime.md:17`, `:50` ; `infra/modules/bff/main.tf:106-107`, `infra/envs/dev/bff/terraform.tfvars:6` |
| SCAL-03 | La couche de données monte en charge (à la demande) | Met | S3 Vectors inchangé (`infra/modules/vector-store/main.tf`, constat du 2026-10-21) ; Memory gérée : `infra/layers/agent/main.tf:79-83` |
| SCAL-04 | Pas de goulot singleton sur le chemin critique | Met | Aucun verrou ni ressource partagée dans le code (`src/rag_bff/handler.py:114-173`, `src/rag_app/runtime.py:60-84`) ; plafonds délibérés et paramétrés ; goulot latent outils/BFF : SCAL-F7 |
| SCAL-05 | Contre-pression, limitation de débit, file sous pic | Met | `infra/modules/web-acl/main.tf:41-62`, `src/rag_bff/handler.py:73-88`, `src/rag_bff/handler.py:137-143`, `src/rag_app/errors.py:39-62` ; pas de file : approprié pour un appel synchrone |
| SCAL-06 | Clés de partition sans point chaud | Partial | Bonne cardinalité par construction (`web/app.js:85-96`, `src/rag_bff/handler.py:94`) ; mais la clé (session = microVM = session Memory) est choisie par le client, sans contrôle : SCAL-F6, SCAL-F8 ; `actorId` constant (`src/rag_app/memory.py:20`), effet non vérifiable en statique |
| SCAL-07 | Sessions sans état (externalisées) | Met | `src/rag_app/memory.py:25-69`, `src/rag_app/runtime.py:68-80`, `docs/adr/0084-memoire-courte-de-la-conversation.md:37` |
| SCAL-08 | Limites de concurrence et protection de l'aval | Met | `infra/modules/bff/main.tf:106-107`, `src/rag_bff/handler.py:45-53` (aucune reprise), `src/rag_app/providers.py:13-23`, `infra/layers/agent/main.tf:114-116`, `infra/modules/rag-tools/main.tf:114-115` |
| SCAL-09 | Limites et quotas compris, marge disponible | Partial | Lambda : `docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:9-22` ; WAF/CloudFront : `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37` ; quotas Bedrock et AgentCore absents (SCAL-F1) |
| SCAL-10 | Essai de charge / modèle de capacité au-delà de l'usage actuel | Missing | Aucun essai depuis la migration ; essais antérieurs au plafond (`APPRENTISSAGE.md:3794-3801`) ; Bedrock suspendu (SCAL-F1) |
| SCAL-11 | Pas de croissance mémoire non bornée ni d'état par instance bloquant | Met | `src/rag_app/handler.py:38-55`, `src/rag_app/runtime.py:37-44` (état en lecture seule) ; historique relu par requête et borné à 5 échanges (`src/rag_app/memory.py:44-53`) ; coût de lecture linéaire : SCAL-F8 |

Calcul : poids applicables = 12,5 (aucun N/A ; SCAL-06 devient applicable avec les sessions du Runtime et de Memory) ; crédits = 1,5×4 + 1 (05) + 0,5 (06) + 1 (07) + 1 (08) + 0,5 (09) + 0 (10) + 1 (11) = 11,0 → **88/100**, maturité 4.

Écart avec le 2026-10-21 (91) : la conception reste sans état et élastique ; la baisse vient de SCAL-06, qui devient applicable avec une clé de session choisie par le client (Partial), et non d'une régression du code.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Refuser `/api/ask` sans `x-session-id` valide au lieu d'ouvrir une session par requête ; alarme sur les sessions et refus du Runtime (SCAL-F6) | S |
| P1 | Au retour de Bedrock, inventorier les quotas Bedrock et AgentCore (Runtime, Gateway, Memory) et écrire l'ADR de capacité ; en déduire la réservation du BFF de prod (SCAL-F1, avant P8.14) | S |
| P2 | Essai de charge court et plafonné en budget sur une réservation relevée temporairement (SCAL-F1, SCAL-10) | M |
| P2 | Règle et contrôle « outils ≥ BFF », validations `reserved_concurrency`, alarme `Throttles` des outils (SCAL-F7) | S |
| P2 | Pagination de `history` bornée à la fenêtre utile, `forget` borné ou asynchrone (SCAL-F8) | S |
| P3 | Documenter le partage des quotas (ADR-0028) et l'effet des IP partagées (ADR-0051) (SCAL-F2, SCAL-F4) | S |
| P3 | Métrique `UpstreamThrottled` sur les journaux du Runtime ; exposer `RAG_MAX_*`, cycle de vie des sessions et `rate_window_seconds` en variables de couche (SCAL-F3, SCAL-F5) | S |

## Notes et hypothèses

- **Mode statique** : aucun quota n'a été lu en direct. Aucune valeur de quota AgentCore n'est citée ici, faute de source dans le dépôt ; elles sont à relever dans Service Quotas (SCAL-F1).
- **Plafonds délibérés** : la réservation de 1 du BFF en dev, celle de 2 des outils, la limite WAF et le délai d'inactivité de 300 s sont des choix documentés (ADR-0026, ADR-0043, ADR-0051, ADR-0080, ADR-0082), non comptés comme des défauts.
- **Contexte de migration respecté** : prod sans couches, ancienne Lambda et LangFuse encore présents (retrait P8.14), `DEV_DEPLOY_ENABLED=false`, couches AgentCore appliquées à la main, Bedrock suspendu : rien de tout cela n'est compté comme un oubli. L'ancienne Lambda n'est plus sur le chemin public (`infra/envs/dev/edge/terraform.tfvars:5`) ; ses limites (`infra/layers/app/main.tf:96-98`) ne sont plus notées.
- **Hypothèse non vérifiable** : l'effet d'un `actorId` constant (`visitor`) sur le partitionnement interne de Memory n'est pas documenté dans le dépôt ; il est signalé, non noté comme défaut.
- **Pas de double comptage** : latence et démarrage à froid → 04 ; abus d'un visiteur anonyme → 02 (SEC-F5), SCAL-F6 n'en garde que l'angle capacité ; alarmes → 01.
- Confiance moyenne : la conception est vérifiée dans le code et l'IaC, mais la capacité réelle (quotas, essai de charge) ne peut pas l'être tant que Bedrock est suspendu.
