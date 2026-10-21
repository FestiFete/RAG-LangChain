# Scalabilité (montée en charge) — Audit

**Score :** 91/100  **Maturité :** 5 (Optimized)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Cette dimension évalue la capacité du système à absorber une hausse de charge, de données ou d'utilisateurs : scalabilité horizontale, absence d'état, élasticité, partitionnement, absence de goulot, gestion de la charge (contre-pression), quotas et marge.

**Hors périmètre (renvois) :** efficacité par requête, mémoire, démarrage à froid → **04-performance-efficiency** ; reprise sur panne, redondance multi-région → **03-reliability** ; couplage lâche → **10-decoupling** ; alarmes et métriques → **01-operational-excellence**.

**Cadrage voulu :** la démo publique (budget < 20-30 €/mois) est **volontairement plafonnée** par une défense en profondeur documentée (ADR-0026 : WAF 30 requêtes/IP/5 min, 1 exécution Lambda réservée en dev et 2 prévues en prod, limites dans le code, budget et coupe-circuit ADR-0054). Ces plafonds sont **choisis et documentés** : ils ne sont pas comptés comme des défauts. La question posée ici est : *si l'on relevait ces plafonds, le système monterait-il en charge, et sait-on où est le prochain mur ?* Le code du laboratoire (scripts V1-V4 à la racine) est hors périmètre.

Mode statique (aucun appel AWS) : les valeurs réelles des quotas du compte n'ont pas pu être lues, et Bedrock est suspendu sur le compte depuis le 2026-10-19 (aucun essai de charge n'est possible pour l'instant).

## Points forts

- **Calcul sans état, prêt pour la scalabilité horizontale** : le seul objet gardé entre deux invocations est le graphe compilé (modèle, base, outils), en lecture seule, reconstructible à chaque démarrage à froid ; aucune donnée d'utilisateur n'y est conservée. — _preuve : `src/rag_app/handler.py:34-45`, `src/rag_app/config.py:63-66`_
- **Aucune session ni mémoire de conversation** : chaque question part d'un état neuf (`MessagesState` initialisé par requête), graphe compilé sans *checkpointer* ; deux requêtes peuvent être servies par deux environnements Lambda distincts sans conséquence. — _preuve : `src/rag_app/agent.py:115-123`, `src/rag_app/agent.py:126-132`_
- **Élasticité gérée et plafond paramétré** : Lambda à la demande ; la réservation d'exécutions est une variable du module (`null` = pas de plafond, sinon N ≥ 1, validée), fixée par environnement dans `terraform.tfvars`. Relever la capacité = changer un nombre, sans toucher au code. — _preuve : `infra/modules/rag-api/main.tf:106-108`, `infra/modules/rag-api/variables.tf:49-58`, `infra/envs/dev/app/terraform.tfvars:4-6`_
- **Contre-pression immédiate et sans coût** : au-delà de la réservation, Lambda refuse en 429 en 0,2 s sans appeler Bedrock (essai documenté : 6 requêtes simultanées → 1 traitée, 5 refusées), avec une alarme sur `Throttles`. — _preuve : `APPRENTISSAGE.md:3794-3801`, `docs/roadmap-production.md:96`, `infra/modules/observability/main.tf:116-131`_
- **Limite de débit en bordure, paramétrée** : règle WAF par IP (limite et fenêtre en variables, validées), relayée par la couche edge ; la page statique est servie depuis le cache CloudFront (24 h), seule `/api/*` atteint la Lambda. — _preuve : `infra/modules/web-acl/main.tf:41-62`, `infra/modules/web-acl/variables.tf:6-26`, `infra/envs/dev/edge/variables.tf:19-23`, `infra/modules/frontend/main.tf:175-197`_
- **Protection de l'aval, réglée selon les recommandations de Bedrock** : `max_output_tokens` toujours explicite (800) : Bedrock réserve « entrée + max_tokens » dans le quota de tokens par minute, une valeur absente réserverait le maximum du modèle et provoquerait du *throttling*. S'y ajoutent une boucle d'agent bornée (`recursion_limit`), une question de 500 caractères au plus et un corps de 4 Ko au plus. — _preuve : `src/rag_app/config.py:31`, `src/rag_app/config.py:47-50`, `src/rag_app/agent.py:47-54`, `src/rag_app/handler.py:26`, `APPRENTISSAGE.md:2386` ; doc : https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html_
- **Couche de données sans serveur, très au-dessus du besoin** : S3 Vectors (146 vecteurs) ; la documentation annonce jusqu'à 2 milliards de vecteurs par index et « des centaines » de `QueryVectors` par seconde et par index, sans capacité à provisionner. Données séparées du calcul. — _preuve : `infra/modules/vector-store/main.tf:14-26`, `docs/adr/0023-amazon-s3-vectors-comme-base-vectorielle.md:9-27` ; doc : https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-limitations.html, https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html_
- **Inférence par profils inter-régions `eu.`** : Bedrock répartit les appels entre plusieurs régions de l'UE (quota « Cross-Region InvokeModel tokens per minute »), et l'IAM l'autorise explicitement (`eu-*`). — _preuve : `infra/envs/dev/app/main.tf:48-52`, `infra/modules/rag-api/main.tf:49-68`_
- **Quota Lambda compris et traité** : quota appliqué au compte (10) et valeur par défaut (1000), règle des 10 exécutions non réservées, voie de retour par ticket ; quota rétabli à 1000. — _preuve : `docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:9-22`, `APPRENTISSAGE.md:3786-3791`_
- **Mémoire bornée** : rien ne s'accumule d'une invocation à l'autre ; le gestionnaire LangFuse est créé par requête et le tampon est vidé avant la réponse. — _preuve : `src/rag_app/tracing.py:42-53`, `src/rag_app/handler.py:147-149`_

## Faiblesses / constats

### [Medium] SCAL-F1 — Quotas Bedrock non inventoriés, pas de modèle de capacité ni d'essai de charge au-delà du plafond

- **Preuve :**
  - aucune mention des quotas Bedrock (tokens par minute, requêtes par minute, « Cross-Model Max Tokens Per Day ») dans `docs/` : seul le quota Lambda est documenté (`docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:11-16`) ;
  - le coût par question en tokens n'est pas borné en pire cas : jusqu'à `max_graph_steps = 10` étapes de graphe (`src/rag_app/config.py:50`), chacune avec un appel LLM qui réserve « entrée + 800 » tokens (`src/rag_app/config.py:31`) ;
  - les seuls essais de concurrence portent sur le plafond actuel : 6 requêtes simultanées (`APPRENTISSAGE.md:3794-3801`) et 3 démarrages à froid simultanés (`APPRENTISSAGE.md:3183`) ;
  - doc : https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html (TPM et RPM par modèle et par région, multiplicateur sur les tokens de sortie).
- **Impact :** si l'on relève les plafonds (réservation, WAF), le prochain mur est le quota Bedrock de Claude Haiku 4.5 et de Cohere Embed v4 via `eu.`. Sa valeur pour ce compte récent n'est pas connue. On ne sait donc pas dire combien d'exécutions simultanées le compte peut réellement servir sans `ThrottlingException`, ni si la réservation de 2 prévue en prod est en dessous de ce seuil, ni à partir de quand le quota journalier de tokens du compte coupe la démo. Le plafond est délibéré ; ce qui manque, c'est de savoir où se trouve la limite suivante, au-dessus de lui.
- **Recommandation :** (1) Relever dans Service Quotas (lecture seule, dès que Bedrock sera rétabli), pour `eu-west-3`, les quotas TPM et RPM « Cross-Region » des deux modèles et le quota journalier, puis les consigner dans un ADR de capacité. (2) Établir une formule : `concurrence_max ≈ TPM / (appels LLM par question × (entrée + 800 × multiplicateur de sortie)) × durée moyenne d'une question en minutes`, alimentée par les métriques `InputTokens` et `OutputTokens` déjà publiées. (3) Fixer la réservation de prod sous ce seuil, avec une marge. (4) Faire un court essai de charge (quelques dizaines de requêtes, budget plafonné) sur un plafond relevé temporairement, une fois Bedrock rétabli.
- **Solution alternative :** aucune nécessaire. L'architecture est la bonne ; il manque la donnée de capacité, pas un changement de conception.

### [Low] SCAL-F2 — dev et prod puiseront dans les mêmes quotas Bedrock du compte

- **Preuve :** un seul compte pour les deux environnements, isolation seulement logique (`docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:13`, `docs/adr/0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md:25`) ; le garde-fou qualité de la CI appelle la Lambda dev à chaque déploiement (`.github/workflows/deploy-dev.yml:133`) ; les quotas Bedrock sont par modèle, par région et **par compte** (doc : https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html).
- **Impact :** les réservations Lambda isolent bien la concurrence de calcul, mais pas les tokens Bedrock. Une évaluation de la CI ou un emballement en dev consomme le même quota TPM que la prod et peut la faire refuser. ADR-0028 n'envisage que le risque de permissions.
- **Recommandation :** mentionner ce partage dans ADR-0028 ou dans l'ADR de capacité (SCAL-F1) ; lancer les évaluations hors des heures de démonstration ; à terme, un compte par environnement (déjà rendu possible par le paramétrage du compte).
- **Solution alternative :** aucune nécessaire à l'échelle actuelle ; la séparation en comptes (AWS Organizations) est l'évolution déjà prévue.

### [Low] SCAL-F3 — Saturation de Bedrock non distinguée : 500 générique, reprises implicites, pas de métrique dédiée

- **Preuve :** toute exception, `ThrottlingException` comprise, devient un 500 « Erreur interne » (`src/rag_app/handler.py:144-146`) ; clients Bedrock créés sans configuration de reprise explicite, donc avec les valeurs par défaut de botocore (`src/rag_app/providers.py:26-32`, `src/rag_app/providers.py:43-48`) ; une seule métrique `InternalErrors`, toutes causes confondues (`infra/modules/observability/main.tf:54`).
- **Impact :** une fois les plafonds relevés, la saturation de l'aval ne se distingue pas d'un défaut. Le client ne reçoit ni 429/503 ni `Retry-After`. Les reprises implicites (backoff de botocore) s'enchaînent dans la boucle de l'agent et rapprochent la requête du délai de 30 s de CloudFront (`infra/modules/frontend/main.tf:170`). Le *throttling* Bedrock n'a ni compteur ni alarme dédiés.
- **Recommandation :** intercepter `ThrottlingException` (et `ServiceQuotaExceededException`) pour renvoyer 503 + `Retry-After` ; configurer explicitement `botocore.config.Config(retries={"mode": "adaptive" ou "standard", "max_attempts": …})` en tenant compte du délai de 30 s ; journaliser `errorType` et en tirer une métrique `BedrockThrottles`. Renvoi : 03-reliability (reprises) et 01-operational-excellence (alarme).
- **Solution alternative :** aucune nécessaire.

### [Low] SCAL-F4 — La limite par IP pénaliserait une audience derrière une adresse partagée

- **Preuve :** agrégation par `IP`, tous chemins (`infra/modules/web-acl/main.tf:49-55`) ; environ 27 questions par IP sur 5 min (`docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:37`) ; l'effet d'une IP partagée n'est noté que pour le testeur (`APPRENTISSAGE.md:3482`).
- **Impact :** pour une audience plus large qui partage une adresse IP (salle de classe, entreprise derrière un NAT, CGNAT mobile), le plafond s'applique à **tout le groupe**. La limite par IP ne passe pas à l'échelle de façon proportionnelle aux utilisateurs. Le choix est délibéré pour borner les coûts ; seul l'effet sur les groupes n'est pas documenté.
- **Recommandation :** noter cette conséquence dans ADR-0051. Si l'audience croît : relever `rate_limit` (déjà une variable), restreindre la limite à `/api/` (le forfait Pro autorise les filtres de portée) ou passer à une clé d'agrégation personnalisée.
- **Solution alternative :** aucune nécessaire tant que la démo reste confidentielle.

### [Info] SCAL-F5 — Limites applicatives écrites en dur dans la couche dev

- **Preuve :** `RAG_MAX_OUTPUT_TOKENS`, `RAG_MAX_QUESTION_CHARS` et `RAG_MAX_GRAPH_STEPS` sont écrits en littéraux dans `infra/envs/dev/app/main.tf:77-79` (et non en variables comme `reserved_concurrency` ou `memory_size`) ; `rate_window_seconds` n'est pas exposé par la couche edge (`infra/envs/dev/edge/main.tf:19-25`).
- **Impact :** faible. Régler ces limites pour la prod obligera à modifier le `main.tf` de la couche plutôt que son `terraform.tfvars`. C'est un risque de divergence entre environnements, pas un frein à la montée en charge.
- **Recommandation :** les exposer comme variables de couche avec les valeurs actuelles par défaut.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SCAL-01 | Calcul sans état permettant la scalabilité horizontale | Met | `src/rag_app/handler.py:34-45`, `src/rag_app/agent.py:115-132` |
| SCAL-02 | Auto-scaling / élasticité à la demande | Met | `infra/modules/rag-api/main.tf:96-108`, `infra/modules/rag-api/variables.tf:49-58`, `infra/envs/dev/app/terraform.tfvars:4-6` ; doc : https://aws.amazon.com/lambda/faqs/ (1 000 exécutions / 10 s par fonction) |
| SCAL-03 | La couche de données monte en charge (à la demande) | Met | `infra/modules/vector-store/main.tf:4-26` ; doc : https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-limitations.html |
| SCAL-04 | Pas de goulot singleton sur le chemin critique | Met | `src/rag_app/handler.py:123-156` (aucun verrou ni ressource partagée en code) ; `infra/envs/dev/app/main.tf:48-52` (profils `eu.` inter-régions). Le seul goulot est le quota Bedrock, géré par AWS (voir SCAL-09) |
| SCAL-05 | Contre-pression, limitation de débit, file sous pic | Met | `infra/modules/web-acl/main.tf:41-62`, `APPRENTISSAGE.md:3794-3801`. Pas de file : approprié pour un appel synchrone avec réponse immédiate |
| SCAL-06 | Clés de partition sans point chaud | N/A | Aucun stockage partitionné par clé (ni DynamoDB, ni Kinesis) ; un seul index S3 Vectors de 146 vecteurs, sans clé de partition à concevoir (`infra/modules/vector-store/main.tf:14-26`) |
| SCAL-07 | Sessions sans état (externalisées) | Met | Aucune session ni mémoire : `src/rag_app/agent.py:126-132`, `src/rag_app/handler.py:123-156` |
| SCAL-08 | Limites de concurrence et protection de l'aval | Met | `infra/modules/rag-api/main.tf:106-108`, `src/rag_app/config.py:31`, `src/rag_app/config.py:47-50`, `src/rag_app/agent.py:129-132` (gestion du *throttling* à affiner : SCAL-F3) |
| SCAL-09 | Limites et quotas compris, marge disponible | Partial | Lambda : `docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md:9-22` ; CloudFront Free (1 M de requêtes, 100 Go) : `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:9` ; WAF : `infra/modules/web-acl/main.tf:3`. Quotas Bedrock absents (SCAL-F1) |
| SCAL-10 | Essai de charge / modèle de capacité au-delà de l'usage actuel | Missing | Essais limités au plafond actuel (`APPRENTISSAGE.md:3794-3801`, `APPRENTISSAGE.md:3183`) ; aucun modèle de capacité (SCAL-F1) |
| SCAL-11 | Pas de croissance mémoire non bornée ni d'état par instance bloquant | Met | `src/rag_app/handler.py:34-53`, `src/rag_app/handler.py:147-149`, `src/rag_app/tracing.py:42-53` |

Calcul : poids applicables = 11,5 (SCAL-06 exclu) ; crédits = 1,5×4 + 1 + 1 + 1 + 0,5 (SCAL-09) + 0 (SCAL-10) + 1 = 10,5 → **91/100**, maturité 5.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Inventorier les quotas Bedrock (TPM et RPM inter-régions de Haiku 4.5 et Cohere Embed v4, quota journalier de tokens), écrire un ADR de capacité avec la formule de concurrence maximale et en déduire la réservation de prod (SCAL-F1) | S |
| P2 | Après le rétablissement de Bedrock, faire un essai de charge court et plafonné en budget sur une réservation relevée temporairement (SCAL-F1, SCAL-10) | M |
| P2 | Intercepter `ThrottlingException` → 503 + `Retry-After`, rendre la configuration des reprises botocore explicite, ajouter une métrique `BedrockThrottles` (SCAL-F3) | S |
| P3 | Documenter le partage des quotas Bedrock entre dev et prod (ADR-0028) et l'effet de la limite par IP sur les adresses partagées (ADR-0051) (SCAL-F2, SCAL-F4) | S |
| P3 | Exposer `RAG_MAX_*` et `rate_window_seconds` comme variables de couche (SCAL-F5) | S |

## Notes et hypothèses

- **Mode statique** : aucune valeur de quota n'a été lue en direct (ni `service-quotas`, ni `lambda get-account-settings`). Les valeurs de quota Lambda citées viennent de la documentation du dépôt (ADR-0043, APPRENTISSAGE.md) et n'ont pas été vérifiées. Les limites S3 Vectors, Bedrock, Lambda et CloudFront citées viennent de la documentation AWS officielle consultée par le MCP AWS.
- **Plafonds délibérés** : la réservation de 1 (dev) et de 2 (prod prévue), la limite WAF de 30 requêtes/IP/5 min et le forfait CloudFront Free (allocation de 1 M de requêtes et 100 Go, « not hard limits » d'après la documentation) sont des choix documentés (ADR-0026, ADR-0043, ADR-0051) et ne sont pas notés comme des défauts. Ils sont tous paramétrés : les relever ne demande aucun changement de conception.
- **Pas de double comptage** : la latence, le démarrage à froid (≈ 1 s) et la mémoire de 1024 Mo relèvent de 04-performance-efficiency ; la région unique et la bascule d'origine relèvent de 03-reliability ; l'alarme dédiée au *throttling* Bedrock est à compter en 01-operational-excellence (renvoi SCAL-F3).
- **Bedrock suspendu** sur le compte (Error 002) : aucun essai de charge n'est possible pour l'instant, ce qui explique en partie SCAL-10 sans l'excuser.
- La confiance reste moyenne : la note élevée vient d'une conception sans serveur et sans état, vérifiée dans le code, mais la capacité réelle au-delà des plafonds (quotas Bedrock) n'a pas pu être vérifiée.
