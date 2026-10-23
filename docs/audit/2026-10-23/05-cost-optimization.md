# Optimisation des coûts (05) — Audit

**Score :** 87/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-21) :** 89/100 → **actuel :** 87/100

## Charte et périmètre

Capacité à fournir le résultat attendu au coût le plus bas : éviter le gaspillage, dimensionner au plus juste, choisir le bon modèle de tarification, rendre les coûts visibles et attribuables, maîtriser la dépense dans le temps. Ancrage : pilier *Cost Optimization* du AWS Well-Architected Framework (COST01 gestion financière, COST03 attribution, COST06 dimensionnement). Le serveur MCP de documentation AWS n'étant pas disponible pour ce ré-audit, les critères sont ancrés sur les URL déjà citées dans l'audit du 2026-10-21 et sur celles que le dépôt cite lui-même (tarifs AgentCore, forfait CloudFront).

Ne couvre PAS : le réglage fin des performances (→ Efficacité des performances, 04 ; seul l'arbitrage prix/performance est traité ici), la justesse de la mise à l'échelle (→ Scalabilité, 11), la résistance aux abus en tant que contrôle de sécurité (→ Sécurité, 02 ; ici seul l'effet sur la facture est noté).

Périmètre audité (commit `3bddbf1d603f`) : couche `account` (budget, coupe-circuit, Transaction Search, piste CloudTrail), `shared`, modules `agent-runtime`, `agentcore-gateway`, `bff`, `rag-tools`, `budget-guard`, `observability`, `container-registry`, couches `layers/{agent,bff,edge,observability,tools,gateway}` et racines `envs/dev/*`, `src/rag_bff/handler.py`, `src/rag_app/errors.py`, `scripts/everything.sh`, `scripts/env.sh`, `scripts/evaluate_agentcore.py`, ADR-0054, ADR-0061, ADR-0070 à ADR-0087, `docs/roadmap-agentcore.md`, extraits ciblés d'`APPRENTISSAGE.md`. Mode statique, sans appel AWS.

Contexte : démo publique pédagogique, un compte (eu-west-3), budget cible 20 $/mois ; migration vers AgentCore en cours (P8.1 à P8.10 faits) ; Bedrock suspendu (l'agent répond 503 « en pause ») ; dev seul déployé, prod sans couche ; l'ancienne Lambda (`app`, `rag-api`) et LangFuse seront retirés à P8.14 ; **P8.11 FinOps reste à faire** (coupe-circuit déjà étendu en P8.8, étiquettes de répartition, détection d'anomalies, AWS FinOps Agent, coût par question mesuré : `docs/roadmap-agentcore.md:103-106`). Ces éléments planifiés ne sont pas comptés comme des oublis.

## Différentiel avec le 2026-10-21

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| COST-F1 | Medium | Coût dominant (Bedrock) non attribuable par environnement ; attribution par étiquettes non activée ni codifiée | Partiellement corrigé | Budget et coupe-circuit déplacés dans une couche de compte qui protège tous les environnements : `infra/account/main.tf:1-4`, `infra/account/main.tf:78-87`, `docs/adr/0061-couche-de-compte-budget-et-coupe-circuit-pour-tous-les-environnements.md:14-15`. Restent ouverts : profil système `eu.` non étiquetable (`infra/layers/agent/variables.tf:32-36`), aucune ressource `aws_ce_cost_allocation_tag` dans `infra/`, budget par environnement écarté en connaissance de cause (`docs/adr/0061-…:26`), étiquette `Owner` toujours annoncée sans exister (`docs/roadmap-production.md:70`) |
| COST-F2 | Medium | Fenêtre de dépassement du coupe-circuit : le budget de 20 $ n'est pas un plafond strict | Toujours ouvert | L'alarme de coût estimé ne fait que notifier : `infra/modules/observability/main.tf:192-200` ; « Fenêtre de dépassement inchangée (délai de facturation de Budgets, COST-F2) : traitée à part » : `docs/adr/0061-…:35` |
| COST-F3 | Low | Mémoire Lambda : 80 % inutilisée, réglage empirique reporté | Sans objet | La Lambda d'agent (`rag-api`, 1024 Mo) n'est plus sur le chemin servi : `/api/*` va au BFF (`infra/envs/dev/edge/terraform.tfvars:4-5`), BFF à 256 Mo (`infra/modules/bff/variables.tf:28-32`) ; retrait de `rag-api` prévu à P8.14 (`docs/roadmap-agentcore.md:120`). Le dimensionnement du nouveau chemin est traité en COST-02 |
| COST-F4 | Low | Estimation du coût Bedrock : prix codés en dur et périmètre limité à la génération | Toujours ouvert | Prix Haiku 4.5 en dur : `infra/modules/observability/variables.tf:55-65` ; expression : `infra/modules/observability/main.tf:8-9` ; modèle choisi dans une autre couche sans lien avec ces prix : `infra/layers/agent/variables.tf:32-36` |
| COST-F5 | Low | `PriceClass_All` codé en dur, indépendamment du forfait CloudFront | Toujours ouvert | `price_class = "PriceClass_All"` (commentaire ajouté : « exigé par le forfait ») : `infra/layers/edge/main.tf:43`, alors que le forfait reste optionnel : `infra/layers/edge/main.tf:48-49`, `infra/layers/edge/variables.tf:24-33` |
| COST-F6 | Low | Détection d'anomalies de coûts non codifiée | Toujours ouvert (planifié P8.11) | Aucune ressource `aws_ce_anomaly_monitor` / `aws_ce_anomaly_subscription` dans `infra/` ; inscrit à P8.11 : `docs/roadmap-agentcore.md:104` |

Bilan : 0 corrigé, 1 partiellement corrigé, 4 toujours ouverts, 1 sans objet. Nouveaux constats : COST-F7 (Medium), COST-F8 (Low).

## Ce que la migration AgentCore apporte au pilier

- **Runtime** : microVM par session, facturée tant qu'elle vit ; délai d'inactivité réduit de 900 s (défaut AWS) à 300 s, vie maximale 1 h, image ARM64, réseau `PUBLIC` sans NAT (~32 $/mois écartés). Tarifs consignés : 0,1276 $ par vCPU-heure (CPU non facturé pendant l'attente des E/S), 0,0169 $ par Go-heure. — `infra/modules/agent-runtime/main.tf:162-175`, `infra/modules/agent-runtime/variables.tf:58-68`, `docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md:17-18`, `docs/adr/0080-l-agent-sur-agentcore-runtime.md:17`, `docs/adr/0080-…:43`.
- **Gateway** (0,005 $ pour 1 000 appels) sans recherche sémantique des outils ; **Policy** (0,000025 $ par décision), qui refuse un appel hors liste avant toute Lambda ou lecture S3 Vectors ; **Identity** gratuit. — `infra/modules/agentcore-gateway/main.tf:114`, `docs/adr/0074-gateway-agentcore-mcp-devant-les-outils.md:34`, `docs/adr/0076-politiques-cedar-des-appels-d-outils.md:51-53`, `docs/adr/0075-entree-de-la-gateway-reservee-au-runtime.md:48`.
- **Memory courte** seulement (pas de mémoire longue, pas de stratégie d'extraction), événements expirés à 7 jours (minimum du service), 1 $ par Go ingéré. — `infra/layers/agent/main.tf:79-83`, `docs/adr/0084-memoire-courte-de-la-conversation.md:44`.
- **Observabilité** : Transaction Search avec 1 % d'indexation (gratuit), traces à 0,35 $/Go ; métriques EMF d'ADOT coupées (0,30 $ chacune par mois) ; copie OTLP des journaux coupée ; conservation des journaux du Runtime fixée à 14 jours ; `aws/spans` à 30 jours, fixé par X-Ray (hors Terraform). — `infra/account/main.tf:89-98`, `infra/account/main.tf:139-150`, `infra/account/variables.tf:36-45`, `infra/layers/agent/main.tf:57-63`, `infra/modules/agent-runtime/main.tf:219-241`, `docs/adr/0085-agentcore-observability.md:26`.
- **Piste CloudTrail** : gestion gratuite (première copie), événements de données AgentCore **hors chemin normal** seulement (0,10 $ pour 100 000), pas d'envoi vers CloudWatch Logs, SSE-S3 plutôt qu'une clé KMS, expiration à 90 jours et purge des envois multiparties à 1 jour. — `infra/account/main.tf:157-175`, `infra/account/main.tf:212-226`, `infra/account/main.tf:292-332`, `docs/adr/0087-securite-des-roles-et-des-conversations.md:72-73`.
- **Évaluations** : à la demande (et non en ligne), réservées aux releases, coût affiché par le script (0,26 $ mesurés pour 14 questions). — `scripts/evaluate_agentcore.py:197`, `scripts/evaluate_agentcore.py:273`, `docs/adr/0086-agentcore-evaluations.md:36`, `docs/adr/0086-…:70`, `docs/adr/0070-…:62`.
- **Coupe-circuit étendu** (couche `account`) aux rôles `api`, `runtime` et `tools` lus dans les contrats, et Bedrock réservé par la limite de permissions à ces seuls rôles : aucune dépense Bedrock ne peut venir d'un rôle non protégé (BFF, Gateway, testeur). — `infra/account/main.tf:11-25`, `infra/account/variables.tf:30-34`, `infra/shared/main.tf:9`, `infra/shared/main.tf:79-96`. **Limite** : il ne coupe que Bedrock, pas les coûts propres d'AgentCore (COST-F7), et sa liste de rôles est figée à l'application (COST-F8).
- **P8.11 FinOps** (à faire, non pénalisé) : étiquettes de répartition, détection d'anomalies, AWS FinOps Agent, coût par question mesuré et comparé à la Lambda. — `docs/roadmap-agentcore.md:17`, `docs/roadmap-agentcore.md:103-106`.

## Points forts

- **Architecture toujours 100 % à l'usage, sans coût fixe** : Runtime facturé pendant les sessions seulement, Gateway, Policy et Memory à l'appel, BFF et Lambda d'outils ARM64 sans concurrence provisionnée, aucun VPC ni NAT. — _preuves : `docs/adr/0080-l-agent-sur-agentcore-runtime.md:50`, `infra/modules/agent-runtime/main.tf:162-165`, `infra/modules/bff/main.tf:102-107`, `infra/modules/rag-tools/main.tf:110-115`, `docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md:49`_
- **Chaque brique AgentCore choisie avec son prix, et les options coûteuses écartées par écrit** : VPC (NAT ~32 $/mois), délai d'inactivité par défaut de 900 s, métriques EMF, mémoire longue, évaluation en ligne, recherche sémantique des outils, Browser et Code Interpreter hors du chemin public. — _preuves : `docs/adr/0070-…:17-24`, `docs/adr/0070-…:38`, `docs/adr/0070-…:48-52`, `docs/adr/0080-…:41-43`, `docs/adr/0085-agentcore-observability.md:72`, `infra/modules/agentcore-gateway/main.tf:114`_
- **Coupe-circuit de compte, fermé côté IAM** : un seul budget de compte (consommation brute, alertes 50/80 % et prévision 100 %), action automatique qui refuse Bedrock à tous les rôles qui peuvent l'appeler ; la limite de permissions interdit Bedrock à tout autre rôle du projet, ce qui ferme la voie d'une dépense hors coupe-circuit. — _preuves : `infra/account/main.tf:78-87`, `infra/modules/budget-guard/main.tf:81-143`, `infra/shared/main.tf:79-96`, `docs/adr/0085-…:21`_
- **Économie de la défense en profondeur** : le BFF rejette un corps invalide en 0,2 s sans réveiller le Runtime, n'effectue aucune nouvelle tentative (une question rejouée coûterait deux fois), concurrence réservée à 1 en dev ; Cedar refuse un appel hors liste avant toute Lambda. — _preuves : `src/rag_bff/handler.py:45-53`, `src/rag_bff/handler.py:73-88`, `infra/envs/dev/bff/terraform.tfvars:6`, `docs/adr/0082-le-bff-devant-le-runtime.md:46`, `docs/adr/0082-…:53`, `docs/adr/0076-…:51`_
- **Bornes de coût de l'agent conservées** : 800 tokens de sortie, 500 caractères, 10 étapes du graphe, passés au Runtime. — _preuve : `infra/layers/agent/main.tf:114-116`_
- **Stockage et journaux bornés partout** : piste CloudTrail 90 jours, mémoire 7 jours, journaux Runtime, BFF et outils à 14 jours (Runtime réglé par l'API faute de pouvoir adopter le groupe), ECR (`rag-api` et `rag-agent`) avec expiration des images sans étiquette et 10 images gardées. — _preuves : `infra/account/main.tf:212-226`, `infra/layers/agent/main.tf:79-83`, `infra/modules/agent-runtime/main.tf:219-241`, `infra/modules/bff/variables.tf:51-55`, `infra/modules/rag-tools/variables.tf:46-50`, `infra/shared/main.tf:28-33`, `infra/modules/container-registry/main.tf:38-53`_
- **Observabilité sobre et chiffrée** : traces indexées à 1 % (gratuit), métriques EMF coupées, pas de copie OTLP des journaux, pas de CloudWatch Logs pour la piste, exceptions checkov motivées par le coût (KMS dédié, journaux WAF/CloudFront, VPC). — _preuves : `infra/account/variables.tf:36-45`, `infra/layers/agent/main.tf:60-62`, `infra/account/main.tf:329-331`, `docs/audit/2026-10-23/contexte/checkov-summary.txt` (CKV_AWS_26, CKV_AWS_35, CKV2_AWS_10, CKV_AWS_158, CKV_AWS_117, CKV2_AWS_31)_
- **Environnements éphémères maîtrisés** : `everything.sh down/up` (tout le compte, Transaction Search remis à X-Ray), `env.sh` par environnement, interrupteur `DEV_DEPLOY_ENABLED` créé après qu'une fusion a recréé un WAF facturé (~5 $/mois). — _preuves : `scripts/everything.sh:1-3`, `scripts/everything.sh:104-107`, `scripts/env.sh:1-14`, `docs/adr/0073-interrupteur-du-deploiement-en-dev.md:11`_
- **Forfait CloudFront gratuit conservé** (CDN + WAF à 0 $/mois). — _preuves : `infra/layers/edge/main.tf:46-55`, `infra/layers/edge/variables.tf:24-33`_
- **Coût par passage d'évaluation mesuré et affiché**, évaluations réservées aux releases. — _preuves : `scripts/evaluate_agentcore.py:197`, `scripts/evaluate_agentcore.py:273`, `docs/adr/0086-…:70`_

## Faiblesses / constats

### [MEDIUM] COST-F1 — Coût dominant (Bedrock) non attribuable par environnement ; attribution par étiquettes non activée ni codifiée _(partiellement corrigé)_

- **Preuves :**
  - Corrigé : budget et coupe-circuit dans une couche de compte qui protège chaque environnement : `infra/account/main.tf:78-87`, `docs/adr/0061-couche-de-compte-budget-et-coupe-circuit-pour-tous-les-environnements.md:14-15`.
  - Ouvert : l'agent appelle toujours le profil **système** `eu.…` : `infra/layers/agent/variables.tf:32-36`, `infra/layers/agent/main.tf:47-51`. La limite de permissions admet déjà les profils applicatifs (`infra/shared/main.tf:87`), mais aucun n'est créé.
  - Ouvert : étiquettes `default_tags` cohérentes sur toutes les racines, y compris les nouvelles couches (`infra/envs/dev/agent/providers.tf:4-12`, `infra/envs/dev/bff/providers.tf:7-8`, `infra/account/providers.tf:4-12`), mais aucune ressource `aws_ce_cost_allocation_tag` dans `infra/`. Les groupes de journaux créés par AgentCore et X-Ray (`/aws/bedrock-agentcore/runtimes/…`, `aws/spans`) échappent à Terraform, donc à ses étiquettes : `infra/modules/agent-runtime/main.tf:219-223`, `infra/account/main.tf:92-93`.
  - Budget par environnement écarté faute d'attribution Bedrock : `docs/adr/0061-…:26`.
  - Documentation : étiquette `Owner` annoncée sans exister (`docs/roadmap-production.md:70`) ; « tags de coûts » (`docs/architecture/07-production-aws.md:185`).
  - Référence : [COST03-BP02 Add organization information to cost and usage](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/cost_monitor_usage_org_information.html) ; [Application inference profiles — cost attribution](https://docs.aws.amazon.com/bedrock/latest/userguide/cost-mgmt-application-inference-profiles.html).
- **Impact :** sans conséquence tant que dev est seul. À P8.14, la dépense Bedrock de dev et de prod sera indiscernable, et un emballement en dev coupera aussi la prod (choix assumé par ADR-0061:32).
- **Recommandation :** dans P8.11 (déjà prévu) : profils d'inférence applicatifs par environnement passés au Runtime et aux outils ; activation des étiquettes `Project`/`Environment` (`aws_ce_cost_allocation_tag`) dans la couche `account` ; budgets filtrés par environnement en plus du budget de compte ; aligner la documentation sur `Owner`.
- **Solution alternative :** comptes séparés (Organizations) pour dev et prod : attribution native, coupe-circuits indépendants. Avantages : isolation forte, attribution exacte de tout, y compris de ce qu'AgentCore crée hors Terraform. Inconvénients : Organizations, Identity Center, OIDC par compte. Effort : L. Impact croisé : security +, operational-excellence −/+.

### [MEDIUM] COST-F2 — Fenêtre de dépassement du coupe-circuit : le budget de 20 $ n'est pas un plafond strict _(toujours ouvert)_

- **Preuves :**
  - Budgets mis à jour quelques fois par jour : `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:40` ; la fenêtre est reconnue comme inchangée par la couche de compte : `docs/adr/0061-…:35`.
  - L'alarme de coût estimé (minutes) ne fait que notifier : `infra/modules/observability/main.tf:192-200` ; l'option « alarme → action automatique » reste écartée : `docs/adr/0054-…:31`.
  - Débit : BFF à 1 exécution réservée (`infra/envs/dev/bff/terraform.tfvars:6`), WAF à 30 requêtes / 5 min **par IP** (`infra/layers/edge/variables.tf:18-22`).
- **Impact :** inchangé (estimation du 2026-10-21 : quelques dollars par heure de saturation distribuée au coût Bedrock typique, sur une fenêtre de détection de plusieurs heures). Avec AgentCore, chaque question ajoute un démarrage à froid (~5 s, `docs/adr/0080-…:30`), ce qui réduit un peu le débit maximal, mais ne ferme pas la fenêtre.
- **Recommandation :** action automatique sur l'alarme `rag-<env>-bedrock-cost-daily` (EventBridge → SSM Automation qui attache `rag-account-deny-bedrock`), plus une alarme sur 1 h ; Budgets reste le dernier filet. À traiter avec COST-F7, qui demande le même mécanisme.
- **Solution alternative :** quota applicatif de questions par jour (compteur atomique DynamoDB à la demande) vérifié par le BFF avant `InvokeAgentRuntime`, 429 au-delà. Avantages : plafond strict et immédiat, qui borne aussi les coûts AgentCore (COST-F7). Inconvénients : une dépendance de plus sur le chemin, quelques centimes par mois. Effort : M. Impact croisé : security +, reliability −/+.

### [MEDIUM] COST-F7 — Le coupe-circuit ne coupe que Bedrock : les coûts propres d'AgentCore (une microVM par session neuve) ne sont ni coupés, ni estimés, ni surveillés _(nouveau)_

- **Preuves :**
  - La politique de refus ne vise que Bedrock (`InvokeModel`, `Converse`…) : `infra/modules/budget-guard/main.tf:16-28` ; le BFF, qui déclenche les sessions du Runtime, n'est pas un rôle protégé : `infra/account/variables.tf:30-34`.
  - Toute requête sans `x-session-id` valide reçoit une session **neuve** : `src/rag_bff/handler.py:91-94` ; `/api/forget` appelle aussi le Runtime : `src/rag_bff/handler.py:128-130`. Une microVM est facturée tant qu'elle vit, soit au moins 300 s après la dernière requête : `docs/adr/0080-…:17`, `docs/adr/0080-…:43`, `infra/modules/agent-runtime/variables.tf:58-62`.
  - Après la coupure de Bedrock, l'agent répond vite « en pause » (`AccessDeniedException` → 503, `src/rag_app/errors.py:65-66`) : le chemin le moins cher pour l'attaquant reste ouvert, et le débit de sessions neuves n'est limité que par la concurrence du BFF et le WAF par IP.
  - L'estimation de coût et son alarme ne portent que sur les tokens Bedrock : `infra/modules/observability/main.tf:8-9`, `infra/modules/observability/main.tf:191-230` ; aucune alarme ni widget sur les métriques gratuites d'AgentCore (`AWS/Bedrock-AgentCore`, citées seulement en commentaire : `infra/modules/agentcore-gateway/main.tf:119`).
  - Référence : [tarifs AgentCore](https://aws.amazon.com/bedrock/agentcore/pricing/) (cités par `docs/adr/0070-…:67`) ; tarifs consignés : `docs/adr/0070-…:18`.
- **Impact (estimation de l'auditeur, hypothèses à vérifier en P8.11) :** avec ~7,7 s par requête à session neuve (`docs/adr/0080-…:30`) et une seule exécution du BFF, environ 450 à 500 sessions neuves par heure ; avec 0,5 Go consommé par microVM pendant ~5 min et 1 vCPU actif ~7 s, environ 0,001 $ par session, soit **≈ 0,45 $/h, ≈ 10 $/jour**, que le coupe-circuit **n'arrête pas**. Une saturation soutenue d'un week-end dépasserait à elle seule le budget mensuel. La dépense reste bornée par le débit (concurrence 1) et signalée par e-mail (budget, alarme d'invocations > 300/h : `infra/modules/observability/main.tf:174-189`), d'où `Medium` et non `High`. L'ancienne architecture n'avait pas ce risque : une requête refusée coûtait ~0,00003 $ de Lambda.
- **Recommandation :** (1) étendre le coupe-circuit au BFF : ajouter `bedrock-agentcore:InvokeAgentRuntime` à la politique de refus (ou une seconde action Budgets) et le rôle `rag-<env>-bff` aux rôles protégés ; (2) mesurer en P8.11 la consommation réelle d'une session (vCPU, Go, durée) et ajuster `idle_session_timeout_s` (60 s minimum autorisé ; la conversation vit dans Memory, pas dans la microVM) ; (3) ajouter au tableau de bord et à l'alarme de coût une estimation AgentCore (sessions × durée × prix) à partir des métriques `AWS/Bedrock-AgentCore`.
- **Solution alternative :** quota applicatif (voir COST-F2) ou, plus simple, faire passer `reserved_concurrency` du BFF à 0 par une action automatique (SSM Automation) sur alarme : coupe toute la chaîne (Runtime, Gateway, Memory, Bedrock) en une opération. Avantages : couvre tous les coûts variables d'un coup. Inconvénients : la page renvoie 429/503 à tous ; un mécanisme de plus à tester et à réarmer. Effort : M. Impact croisé : security + (abus), reliability −/+.

### [LOW] COST-F4 — Estimation du coût Bedrock : prix codés en dur et périmètre partiel _(toujours ouvert)_

- **Preuves :** prix Haiku 4.5 en dur : `infra/modules/observability/variables.tf:55-65` ; expression limitée à la génération : `infra/modules/observability/main.tf:8-9` ; modèle variable dans la couche `agent` sans lien avec ces prix : `infra/layers/agent/variables.tf:32-36`.
- **Impact :** un changement de modèle ou de prix fausserait l'alarme et le tableau de bord, première ligne de défense si COST-F2 est corrigé.
- **Recommandation :** publier les prix avec l'identifiant du modèle dans le contrat SSM de la couche `agent` et les lire dans `observability`.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F5 — `PriceClass_All` codé en dur, indépendamment du forfait _(toujours ouvert)_

- **Preuves :** `infra/layers/edge/main.tf:43` (justifié par le forfait en commentaire) ; forfait optionnel : `infra/layers/edge/main.tf:48-49`, `infra/layers/edge/variables.tf:24-33`. Référence : [forfait CloudFront à prix fixe](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) (cité par `docs/adr/0068-deployer-et-detruire-un-environnement-scripts-env.md:26`).
- **Impact :** si `pricing_plan_tier = null`, la distribution garde la classe de prix la plus chère sans décision explicite.
- **Recommandation :** `price_class = var.pricing_plan_tier == null ? "PriceClass_100" : "PriceClass_All"`.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F6 — Détection d'anomalies de coûts non codifiée _(toujours ouvert, planifié P8.11)_

- **Preuves :** aucune ressource `aws_ce_anomaly_monitor` / `aws_ce_anomaly_subscription` dans `infra/` ; inscrit à P8.11 : `docs/roadmap-agentcore.md:104`. Référence : [AWS Cost Anomaly Detection](https://aws.amazon.com/aws-cost-management/aws-cost-anomaly-detection/).
- **Impact :** plus sensible qu'au 2026-10-21 : la facture compte désormais davantage de services (AgentCore Runtime, Memory, Gateway, Policy, X-Ray/Transaction Search, CloudTrail données) dont aucun n'a d'alarme de coût propre (voir COST-F7).
- **Recommandation :** moniteur par service et abonnement à seuil faible vers le sujet `rag-account-budget`, dans la couche `account` (P8.11).
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F8 — Liste des rôles protégés figée à l'application de la couche `account` _(nouveau)_

- **Preuves :** rôles lus dans les contrats SSM présents au moment du plan : `infra/account/main.tf:14-25` ; un environnement sans rôle ne produit qu'un **avertissement** (`check`) : `infra/account/main.tf:27-36` ; la couche `account` est appliquée à la main et `env.sh up` ne la réapplique pas : `infra/account/main.tf:4`, `scripts/env.sh:11-12` ; la limite de permissions autorise Bedrock à tout rôle `rag-*-runtime`, `rag-*-tools`, `rag-*-api`, existant ou futur : `infra/shared/main.tf:9`, `infra/shared/main.tf:79-96`. Constat déjà observé : prod n'a aucun rôle protégé aujourd'hui (`docs/adr/0085-…:21`).
- **Impact :** un rôle qui appelle Bedrock créé après la dernière application de `account` (prod à P8.14, nouvel environnement) dépense hors coupe-circuit jusqu'à la réapplication manuelle, sans erreur bloquante.
- **Recommandation :** publier la liste des rôles protégés dans le contrat `/rag/account/…` et ajouter dans les couches `agent`, `tools` (et `app`) un `check` ou une `precondition` qui vérifie que leur rôle y figure ; ou faire réappliquer `account` par `env.sh up` après les couches d'environnement, comme le fait déjà `everything.sh up` (`scripts/everything.sh:205-206`).
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| COST-01 | Modèle de tarification adapté à l'usage (serverless/à la demande vs provisionné/Savings Plans) | Met | `docs/adr/0070-…:17-24` ; `docs/adr/0080-…:50` ; `infra/modules/agent-runtime/main.tf:162-175` ; `infra/modules/bff/main.tf:102-107` ; `infra/layers/edge/main.tf:46-55` |
| COST-02 | Aucune ressource inactive/surdimensionnée ; preuves de dimensionnement | Partial | `infra/modules/agent-runtime/variables.tf:58-68` et `docs/adr/0080-…:43` (300 s au lieu de 900 s, raisonné) ; `infra/modules/bff/variables.tf:28-32`, `infra/modules/rag-tools/variables.tf:28-32` (256 Mo) ; aucune mesure de consommation d'une session du Runtime (mesure prévue P8.11, Bedrock suspendu), voir COST-F7 |
| COST-03 | Mise à zéro / arrêt automatique pour le hors-prod et les charges en rafales | Met | `infra/modules/agent-runtime/main.tf:171-175` ; `docs/adr/0080-…:50` ; `docs/adr/0074-…:34` ; `docs/adr/0076-…:53` |
| COST-04 | Cycles de vie du stockage (tiering, expiration, conservation des journaux bornée) | Met | `infra/account/main.tf:212-226` ; `infra/layers/agent/main.tf:79-83` ; `infra/modules/agent-runtime/main.tf:219-241` ; `infra/modules/bff/variables.tf:51-55` ; `infra/modules/container-registry/main.tf:38-53` ; `docs/adr/0085-…:34` (`aws/spans` 30 j, hors Terraform) |
| COST-05 | Étiquettes de répartition des coûts / stratégie d'attribution | Partial | `infra/envs/dev/agent/providers.tf:4-12` (étiquettes cohérentes) ; Bedrock non attribuable `infra/layers/agent/variables.tf:32-36` ; aucune activation codifiée (COST-F1) |
| COST-06 | Budgets/alertes ou détection d'anomalies de coûts | Met | `infra/account/main.tf:78-87` ; `infra/modules/budget-guard/main.tf:81-143` ; `infra/modules/observability/main.tf:174-230` ; `docs/adr/0085-…:21` (limites : COST-F2, COST-F6, COST-F7, COST-F8) |
| COST-07 | Évite les fonctionnalités managées coûteuses quand une option moins chère convient (justifié) | Met | `docs/adr/0070-…:48-52` ; `docs/adr/0080-…:41-43` ; `infra/modules/agentcore-gateway/main.tf:114` ; `infra/layers/agent/main.tf:60` ; `docs/adr/0087-…:72-73` ; `docs/adr/0086-…:36` |
| COST-08 | Coûts de transfert de données pris en compte (inter-AZ/région/NAT) | Met | `infra/modules/agent-runtime/main.tf:162-165` (pas de NAT) ; `docs/adr/0070-…:49` ; `infra/account/main.tf:295` (gestion multi-région, première copie gratuite) ; forfait CloudFront `infra/layers/edge/main.tf:46-55` |
| COST-09 | Environnements éphémères/dev détruits ou planifiés | Met | `scripts/everything.sh:1-3`, `scripts/everything.sh:104-107` ; `scripts/env.sh:1-14` ; `docs/adr/0073-…:11` (interrupteur `DEV_DEPLOY_ENABLED`) |
| COST-10 | Coût de l'observabilité borné (rétention, échantillonnage) | Met | `infra/account/variables.tf:36-45` (1 % indexé) ; `infra/layers/agent/main.tf:57-63` ; `infra/modules/agent-runtime/variables.tf:103-107` ; `infra/account/main.tf:329-331` ; `docs/adr/0085-…:26` |
| COST-11 | Usage efficace par unité de valeur métier (métrique indicative) | Partial | Tokens et coût Bedrock estimé : `infra/modules/observability/main.tf:50-63`, `infra/modules/observability/main.tf:254-264` ; coût par évaluation : `scripts/evaluate_agentcore.py:273` ; coût par question de l'architecture AgentCore non mesuré (Bedrock suspendu ; prévu P8.11 : `docs/roadmap-agentcore.md:106`) |

Calcul : crédits = 1,5 + 0,75 + 1 + 1,5 + 0,5 + 1 + 1 + 1 + 0,5 + 1 + 0,25 = 10,0 ; poids applicables = 11,5 ; score = 100 × 10,0 / 11,5 = 86,96 → **87** (maturité 4).

Évolution par critère depuis le 2026-10-21 : COST-02 reste `Partial` (le sujet passe de la mémoire de la Lambda à la consommation du Runtime) ; COST-11 passe de `Met` à `Partial` (l'unité de coût mesurée portait sur l'ancienne architecture, plus servie) ; les autres sont inchangés.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | COST-F7 : étendre le coupe-circuit au BFF (refus de `InvokeAgentRuntime`, rôle `rag-<env>-bff` protégé) | S |
| P1 | COST-F2 + COST-F7 : action automatique sur alarme de coût (EventBridge → SSM Automation : attacher la politique de refus ou mettre la concurrence du BFF à 0), alarme sur 1 h | M |
| P2 | P8.11 : mesurer une session du Runtime (vCPU, Go, durée), coût par question comparé à la Lambda, ajuster `idle_session_timeout_s` ; estimation AgentCore au tableau de bord | M |
| P2 | COST-F1 (avant P8.14) : profils d'inférence applicatifs par environnement, `aws_ce_cost_allocation_tag`, budgets par environnement | M |
| P2 | COST-F8 : contrat des rôles protégés et `check` dans les couches qui appellent Bedrock, ou réapplication d'`account` dans `env.sh up` | S |
| P3 | COST-F6 : moniteur d'anomalies et abonnement SNS dans la couche `account` (P8.11) | S |
| P3 | COST-F4 : prix du modèle publiés avec son identifiant (contrat de la couche `agent`) | S |
| P3 | COST-F5 : classe de prix conditionnée au forfait | S |
| P3 | Aligner la documentation (étiquette `Owner`, « tags de coûts ») | S |

## Notes et hypothèses

- Mode statique : ni facture par service, ni activation des étiquettes, ni moniteur d'anomalies créé automatiquement, ni rétention réelle des groupes de journaux n'ont été vérifiés en direct. Couverture estimée à 90 %.
- Serveur MCP de documentation AWS indisponible : ancrage sur les URL de l'audit précédent et sur celles citées par le dépôt ; les tarifs AgentCore utilisés sont ceux consignés dans `docs/adr/0070-…:17-24`, non revérifiés par l'auditeur.
- COST-F7 repose sur une estimation : la mémoire réellement consommée par une microVM, la facturation exacte de l'inactivité et la durée d'une requête à session neuve sur le chemin « en pause » sont des hypothèses (0,5 Go, 1 vCPU, ~7,7 s) ; d'éventuels quotas de sessions simultanées du service n'ont pas été pris en compte. À confirmer par la mesure prévue en P8.11.
- Bedrock suspendu : la dépense constatée (0,93 $ à la recréation du budget, `docs/adr/0085-…:21`) n'est pas représentative d'un trafic réel.
- Non pénalisé, conformément au contexte : retrait de `rag-api`, de la couche `app` et de LangFuse (P8.14) ; `DEV_DEPLOY_ENABLED=false` ; couches AgentCore appliquées à la main ; P8.11 FinOps à faire. Le module `rag-api` et le dépôt ECR `rag-api` restent dans `infra/` (coût de stockage négligeable, cycle de vie actif).
- `aws/spans` (30 jours) est conservé par X-Ray hors Terraform ; borne acceptable, mais non codifiée.
- Recoupements : COST-F2 et COST-F7 concernent aussi la Sécurité (02, SEC-F5 : saturation de l'API anonyme) et la Fiabilité (03) ; ils sont notés ici seulement. COST-F8 recoupe l'Excellence opérationnelle (01, couches appliquées hors pipeline) et le Terraform (08).
