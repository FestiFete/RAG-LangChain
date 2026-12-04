# Efficacité des performances (Performance Efficiency) — Audit

**Score précédent (2026-10-23) :** 66/100 → **actuel :** 66/100

**Score :** 66/100  **Maturité :** 3 (Defined)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Ce pilier vérifie que le calcul, le stockage et le réseau sont utilisés efficacement pour tenir les exigences de performance, et que cette efficacité se maintient quand la demande ou la technologie évolue. Il regarde quatre choses : le choix des ressources, les modes d'accès aux données, le cache et l'observabilité des performances. Ancrage : pilier AWS Well-Architected *Performance Efficiency* (principes « use serverless architectures », « experiment more often », « consider mechanical sympathy »).
Références : PERF02-BP04 <https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/perf_compute_hardware_configure_and_right_size_compute_resources.html>, PERF05-BP01 <https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/perf_process_culture_establish_key_performance_indicators.html>, PERF05-BP04 <https://docs.aws.amazon.com/wellarchitected/latest/performance-efficiency-pillar/perf_process_culture_load_test.html>, PERF08-BP04 <https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/perf_tradeoffs_performance_measure.html> (consultée par le serveur MCP de documentation AWS, anti-modèle « You rely on customer feedback and perceptions as your only benchmark »), modes de nouvelles tentatives boto3 <https://docs.aws.amazon.com/boto3/latest/guide/retries.html>.

**Hors périmètre (renvois) :** absorption de la croissance (plafonds d'exécutions réservées, sessions simultanées du Runtime) → **Scalabilité (11)** ; coût des ressources (microVM inactives, filtre Guardrails à 0,00015 $ par question, reranker) → **Optimisation des coûts (05)** ; disponibilité en cas de panne → **Fiabilité (03)** ; mode détection du filtre d'attaques → **Sécurité (02)**.

Périmètre audité : le chemin public servi en dev et en prod depuis le 2026-12-01 (CloudFront → BFF → AgentCore Runtime → Memory / Gateway → Lambda d'outils → S3 Vectors et Bedrock) : `src/rag_app/`, `src/rag_bff/`, `src/rag_tools/`, `Dockerfile.runtime`, `web/`, `infra/modules/{agent-runtime,bff,rag-tools,frontend,observability}`, `infra/layers/{agent,tools,observability,edge}`, `infra/envs/{dev,prod}/{bff,tools}`, ADR-0090, ADR-0094 à ADR-0096, ADR-0101, `retrieval_hard.json`, `scripts/evaluate_retrieval.py`, `evaluate.py`, les workflows `deploy-dev` et `deploy-prod`. L'ancienne Lambda d'agent et LangFuse sont retirés (ADR-0089).

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| PERF-F1 | Medium | Cascade des délais incohérente ; le Runtime continue après l'abandon du BFF | Toujours ouvert | Le BFF tient compte du filtre (lecture `30 − 5 − 3 = 22 s`, `infra/modules/bff/main.tf:123-125`), mais le Runtime n'a toujours aucune échéance et enregistre l'échange après coup (`src/rag_app/runtime.py:68-80`) ; client MCP à `10 s × 2 = 20 s` par appel (`src/rag_app/gateway.py:149`) |
| PERF-F2 | Medium | Aucun objectif de latence ; alarme p95 calée sur le timeout ; la CI ne contrôle pas la latence | Toujours ouvert | `infra/modules/observability/main.tf:199-213` (seuil `timeout × 2/3` = 20 s) ; `docs/exploitation.md:115` ; `evaluate.py:145,157-161` (durée affichée, jamais agrégée ni seuillée) ; `.github/workflows/deploy-prod.yml:75,146-147` (seuils de qualité seulement) |
| PERF-F3 | Low | Délais dupliqués en littéraux entre couches | Toujours ouvert | `infra/modules/frontend/main.tf:170` (`origin_read_timeout = 30` en dur) ; `infra/modules/bff/variables.tf:34-42` (jusqu'à 60 s) ; `infra/layers/observability/main.tf:57-78` (`function_timeout_seconds` non alimenté) |
| PERF-F4 | Low | Pas de cache pour les questions d'exemple fixes | Toujours ouvert | `web/index.html:34-36` ; `/api/*` en `Managed-CachingDisabled` (`infra/modules/frontend/main.tf:21-23,186-197`) |
| PERF-F5 | Low | Utilisation des ressources non suivie ; dimensionnement non mesuré ; aucun test de charge | Partiellement corrigé | Alarmes AgentCore ajoutées (erreurs système, limitations du Runtime et de la Gateway, sessions : `infra/modules/observability/main.tf:270-440`, ADR-0095). Toujours rien sur la Lambda d'outils (alarmes et tableau de bord sur la seule fonction publique, `infra/modules/observability/main.tf:88,182-213,476-488`), aucune latence du Runtime, aucun test de charge |
| PERF-F6 | Info | `flush()` LangFuse synchrone | Sans objet (clos) | LangFuse retiré de la prod (ADR-0089) ; plus aucun import dans `src/` |
| PERF-F7 | Medium | Démarrage à froid payé à chaque nouvelle session | Toujours ouvert (aggravé) | Démarrage « déjà ~10 s » (`docs/adr/0094-profils-d-inference-d-application-etiquetes.md:29`, `web/app.js:9-12`) contre ~5 s mesurés en P8 (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:30`). Seule la perception est traitée (annonce sur la page, `web/app.js:256-258`) ; une session par question sans stockage (`web/app.js:145`) |
| PERF-F8 | Low | Surcoût de latence des sauts jamais mesuré ni suivi par saut | Toujours ouvert | Aucune mesure par saut dans les ADR 0089 à 0101 ; aucune métrique de latence tirée des journaux du Runtime ou des outils (`infra/modules/observability/main.tf:55-67`) |
| PERF-F9 | Medium | Plafond de la Lambda d'outils contre le parallélisme de `ToolNode` | **Corrigé** | `max_concurrency` passé au graphe (`src/rag_app/agent.py:151-152`, `src/rag_app/config.py:74-76`, `infra/layers/agent/main.tf:138-139`) ; règle « plafond des outils = réservation du BFF × 2 » respectée : dev 1 × 2 = 2, prod 2 × 2 = 4 (`infra/envs/dev/tools/terraform.tfvars:7`, `infra/envs/prod/bff/terraform.tfvars:5`, `infra/envs/prod/tools/terraform.tfvars:6`) ; constaté en direct (`contexte/aws/lambda-concurrence.txt`). ADR-0090. Reste la règle non vérifiée par l'outillage : PERF-F15 |
| PERF-F10 | Low | Relecture complète des événements de la session ; effacement un par un | Toujours ouvert | `src/rag_app/memory.py:32-46,63-69` inchangé depuis P8.7 |
| PERF-F11 | Low | Client MCP sans réutilisation de connexion | Toujours ouvert | `src/rag_app/gateway.py:54-58` (`urllib.request.urlopen` à chaque appel) |
| PERF-F12 | Info | Coût en latence d'ADOT non mesuré | Toujours ouvert | `Dockerfile.runtime:45-47` |

Bilan : 1 corrigé, 1 partiellement corrigé, 9 toujours ouverts, 1 sans objet. Trois nouveaux constats : PERF-F13 (filtre d'attaques sérialisé avant l'agent), PERF-F14 (banc de recherche hors CI), PERF-F15 (règle de concurrence entre couches non vérifiée).

## Ce que la reconstruction change pour ce pilier

- **La recherche est enfin mesurée comme une performance.** ADR-0101 compare trois variantes sur 50 questions difficiles (`retrieval_hard.json`) avec le code et la configuration réels de la Lambda d'outils (`scripts/evaluate_retrieval.py:77-105`). Les extraits enrichis portent Hit@4 de 46 à 49/50 et le MRR de 0,81 à 0,94, **sans aucun coût ni aucune latence par question** : le contexte est payé une fois, à l'indexation. Le reranker, qui ajoutait un appel inter-régions (Francfort) à chaque question pour un gain nul sur ce que lit l'agent, est écarté sur mesure. C'est exactement « experiment more often » et PERF08-BP04.
- **Un saut de plus sur le chemin critique.** Le filtre d'attaques (Bedrock Guardrails, STANDARD) passe **avant** l'appel au Runtime : 405 ms en médiane, 549 ms au p95, mesurés (`docs/adr/0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md:45-48`). En mode détection, son verdict ne change rien au parcours, mais le visiteur l'attend quand même (PERF-F13).
- **Le démarrage à froid s'est allongé.** Le projet écrit lui-même « déjà ~10 s » par démarrage de microVM (ADR-0094) et l'annonce au visiteur ; il n'a pas été décomposé (PERF-F7, PERF-F12).
- **Le parallélisme des outils est borné** (PERF-F9 corrigé), et AgentCore est désormais surveillé (erreurs, limitations, sessions). La latence, elle, n'a toujours ni objectif ni décomposition (PERF-F2, PERF-F8).

## Points forts

- **Choix des modèles fondés sur des mesures.** Génération : Claude Haiku 4.5 retenu contre Sonnet 4.6 et un modèle local, à latence égale (2,1 s), plus fidèle et trois fois moins cher. Embedding : Cohere Embed v4 par profil `eu.`. Recherche : extraits enrichis adoptés, reranker écarté, `k = 4` gardé (k = 8 ne rattrapait qu'une question pour plus de tokens). _Preuves : `APPRENTISSAGE.md:2483-2487`, `docs/adr/0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md`, `docs/adr/0037-embeddings-de-production-cohere-embed-v4-via-profil-eu.md`, `docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:13-17,34,45`._
- **Banc de recherche reproductible et fidèle au service.** `evaluate_retrieval.py` lit la configuration de la Lambda déployée (index, modèle, `k`), mesure Hit@1, Hit@k, MRR et les questions « rattrapables », avec un seuil optionnel (`--min-hit-k`) et un mode `--rerank` pour remesurer. Mesure en prod (inventaire du 2026-12-02) : Hit@4 49/50, MRR 0,94. _Preuves : `scripts/evaluate_retrieval.py:1-20,77-105,135-137`, `retrieval_hard.json` (50 questions)._
- **Coût de l'enrichissement sorti du chemin de la requête** : le vecteur de « contexte + extrait » est calculé à l'ingestion, le texte exact est stocké, la Lambda d'outils ne fait rien de plus. _Preuves : `docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:27-29`, `src/rag_app/config.py:66-68`, `src/rag_tools/tools.py:143-148`._
- **Parallélisme des outils borné et aligné sur les réservations** (PERF-F9 corrigé). _Preuves : `src/rag_app/agent.py:151-152`, `src/rag_app/config.py:74-76`, `infra/envs/dev/tools/terraform.tfvars:4-7`, `infra/envs/prod/tools/terraform.tfvars:4-6`, `contexte/aws/lambda-concurrence.txt` (dev-bff 1, dev-tools 2, prod-bff 2, prod-tools 4)._
- **Serverless ARM64 partout, vérifié en direct** : BFF et outils en `python3.13`, `arm64`, 256 Mo, 30 s ; image du Runtime ARM64, `python:3.13-slim` par empreinte, groupe `runtime` seul, bytecode précompilé. _Preuves : `contexte/aws/lambda.json`, `infra/modules/bff/main.tf:112-115`, `infra/modules/rag-tools/main.tf:110-112`, `Dockerfile.runtime:14-35`._
- **Filtre d'attaques mesuré et borné** : CLASSIC contre STANDARD mesurés en latence (médiane et p95) ; client à 1 s de connexion, 2 s de lecture, sans nouvelle tentative ; le délai de lecture du Runtime est réduit d'autant (22 s) pour que le BFF réponde avant d'être coupé. _Preuves : `docs/adr/0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md:45-48`, `src/rag_bff/guardrail.py:49-55`, `infra/modules/bff/main.tf:123-125`._
- **Lecture d'article sans Bedrock, clés gardées 5 min, sur-échantillonnage ×2 de la recherche approximative.** _Preuves : `src/rag_tools/tools.py:22-24,107-131,143-148`._
- **Réutilisation dans l'environnement d'exécution** : graphe, clients, mémoire et client MCP construits une fois par microVM ou par environnement Lambda. _Preuves : `src/rag_app/service.py:27-43`, `src/rag_app/runtime.py:37-44`, `src/rag_bff/handler.py:50-61`, `src/rag_tools/handler.py:29-45`._
- **Surveillance d'AgentCore** : erreurs système et limitations du Runtime et de la Gateway, erreurs de la mémoire, refus Cedar, sessions par heure ; 28 alarmes en place, toutes à l'état OK. _Preuves : `infra/modules/observability/main.tf:270-440`, `docs/adr/0095-alarmes-agentcore.md:15-23`, `contexte/aws/alarmes.json`._
- **Consommation bornée de bout en bout** : corps ≤ 4 Kio, question ≤ 500 caractères, `max_tokens` 800, 10 étapes de graphe, 5 échanges relus, ≤ 10 extraits par article, réservations d'exécutions, limite WAF. _Preuves : `src/rag_bff/handler.py:34,87-88`, `infra/layers/agent/main.tf:135-139`, `src/rag_app/config.py:61-62,71-76`, `src/rag_tools/tools.py:19-21`._
- **Proximité** : eu-west-3, profils `eu.`, CloudFront `PriceClass_All`, HTTP/2 et HTTP/3, IPv6, compression. _Preuves : `infra/layers/agent/variables.tf:32-36`, `infra/layers/edge/main.tf:43`, `infra/modules/frontend/main.tf:149-150,180,193`._

## Faiblesses / constats

### [Medium] PERF-F1 — Délais bornés par appel, mais aucune échéance dans le Runtime : il continue après l'abandon du BFF
- **Statut :** toujours ouvert. Le BFF a gagné une marge pour le filtre, le Runtime n'a pas changé.
- **Preuves :** BFF : lecture du Runtime à `timeout − 5 − 3` = 22 s, une seule tentative (`infra/modules/bff/main.tf:123-125`, `src/rag_bff/handler.py:53-61`) ; CloudFront à 30 s en dur (`infra/modules/frontend/main.tf:170`). Runtime : chaque appel AWS jusqu'à (3 + 10) s × 2 (`src/rag_app/config.py:41-43`) ; client MCP à 20 s par opération (`src/rag_app/gateway.py:57,149`) ; Lambda d'outils à 30 s (`infra/modules/rag-tools/variables.tf:34-38`). Le graphe enchaîne `ListEvents`, au moins un outil, jusqu'à 10 étapes, puis `CreateEvent` (`src/rag_app/runtime.py:68-80`, `src/rag_app/agent.py:144-153`). ADR-0064 écarte toujours l'échéance globale (`docs/adr/0064-robustesse-de-l-api-delais-503-et-index-protege.md:42`) tout en reconnaissant que la somme peut dépasser (`:51`).
- **Impact :** au-delà de 22 s, le visiteur reçoit un 503. Le Runtime termine pourtant la question, consomme les tokens et **enregistre dans la mémoire une réponse que le visiteur n'a jamais vue** (`src/rag_app/runtime.py:76-78`) ; la question suivante s'appuie sur ce tour invisible. Avec un démarrage à froid de ~10 s (PERF-F7), la marge restante pour le modèle et les outils se réduit à une douzaine de secondes.
- **Recommandation :** une échéance par invocation dans le Runtime (par exemple 20 s depuis l'entrée dans `invoke`, réglable par `RAG_*`), vérifiée avant chaque nœud `agent` et chaque appel d'outil ; au-delà, `{"status": 503, "reason": "timeout"}` et pas de `remember`. Délai MCP = `min(restant, 12 s)`. Documenter la chaîne (CloudFront ≥ Lambda BFF > lecture BFF > échéance Runtime > Gateway > outils > appels AWS) et la vérifier par un test.
- **Solution alternative :** réponse diffusée en flux ou invocation asynchrone avec interrogation d'un statut. Avantages : plus de couperet à 22 s, la réponse arrive progressivement. Inconvénients : contrat HTTP, BFF et page à refaire (ADR-0039, ADR-0081). Effort : L. Impact croisé : fiabilité (+), coûts (+), maintenabilité (−).

### [Medium] PERF-F2 — Aucun objectif de latence ; la seule alarme est un garde-fou de timeout ; ni la CI ni les évaluations ne contrôlent la latence
- **Statut :** toujours ouvert.
- **Preuves :** alarme p95 sur la durée du BFF à `function_timeout_seconds × 2/3` = 20 s (`infra/modules/observability/main.tf:199-213`), décrite comme « réponses lentes (p95 > 20 s) » (`docs/exploitation.md:115`). `evaluate.py` chronomètre chaque question mais n'affiche que la durée unitaire, sans agrégat ni seuil (`evaluate.py:145,157-161,183`) ; les portes de `deploy-dev` et `deploy-prod` ne portent que sur la qualité (`.github/workflows/deploy-dev.yml:196,202`, `.github/workflows/deploy-prod.yml:75,146-147`). Aucun SLO dans `docs/exploitation.md` ni dans `docs/architecture/10-agentcore-en-service.md`. Voir PERF05-BP01 et l'anti-modèle de PERF08-BP04.
- **Impact :** le démarrage à froid a doublé (~5 s → ~10 s, PERF-F7) et un saut de ~0,4 s a été ajouté (PERF-F13) sans qu'aucun signal ne le relève. Une régression de 3 s à 15 s ne déclenche ni alerte ni blocage de déploiement.
- **Recommandation :** écrire un SLO distinguant la première question d'une session et les suivantes (par exemple p95 ≤ 12 s et ≤ 5 s, sur `latency_ms` du BFF). Tirer une métrique de `latency_ms` (filtre de métrique) et y caler l'alarme. Agréger la durée dans `evaluate.py` (médiane, p95) et ajouter un seuil à `--gate` : la CI mesure déjà chaque question.
- **Solution alternative :** canari CloudWatch Synthetics par la page publique. Avantages : parcours réel mesuré. Inconvénients : coût Bedrock et microVM, occupe une exécution réservée du BFF. Effort : S à M. Impact croisé : exploitation (+), coûts (−).

### [Medium] PERF-F7 — Le démarrage à froid (~10 s désormais) est payé à chaque nouvelle session, sans décomposition ni atténuation technique
- **Statut :** toujours ouvert, aggravé.
- **Preuves :** « un appel réseau à chaque démarrage de microVM (déjà ~10 s) » (`docs/adr/0094-profils-d-inference-d-application-etiquetes.md:29`) ; la page annonce « une dizaine de secondes pour ce premier message » (`web/app.js:9-12,256-258`) ; la mesure de P8 donnait ~5 s (`docs/adr/0080-l-agent-sur-agentcore-runtime.md:30`) et 4,4 s puis 0,8 s dans la même session (`docs/adr/0083-la-facade-publique-sur-agentcore.md:28`). Inactivité de 300 s (`infra/modules/agent-runtime/variables.tf:58-62`, `infra/modules/agent-runtime/main.tf:173-174`). Le graphe se construit à la première invocation, avec `initialize` et `tools/list` MCP (`src/rag_app/service.py:30-43`, `src/rag_app/gateway.py:79-88,152-154`). Sans `sessionStorage`, chaque question ouvre une session neuve (`web/app.js:145`).
- **Impact :** dans une démo où la plupart des visiteurs posent une à trois questions, la majorité des questions attendent ~10 s de plus que le temps du modèle. L'annonce rend l'attente acceptable, elle ne la réduit pas. Le doublement n'est ni expliqué ni suivi.
- **Recommandation :** (1) décomposer le démarrage par les spans ADOT (montage de l'image, imports, instrumentation, construction du graphe) et le consigner dans un ADR ; (2) garder l'identifiant de session dans une variable du module si le stockage est indisponible ; (3) dissocier « Nouvelle conversation » (effacer la mémoire) du changement de session du Runtime ; (4) différer les imports lourds et alléger le groupe `runtime`.
- **Solution alternative :** préchauffer la session au chargement de la page (`{"action": "warm"}`), qui construit le graphe pendant que le visiteur tape. Avantages : le premier message ne paie plus le démarrage. Inconvénients : une microVM par page vue, surface d'abus à couvrir (WAF, réservation du BFF, alarme de sessions). Effort : S à M. Impact croisé : coûts (−), scalabilité (−), expérience (+).

### [Low] PERF-F13 — En mode détection, le filtre d'attaques est appelé en série avant l'agent, alors que son verdict ne change rien au parcours
- **Preuves :** `screen()` puis `call_runtime()` en séquence (`src/rag_bff/handler.py:141-149`) ; en mode `detect`, seul `blocked` arrête la question, et `detected` passe (`src/rag_bff/guardrail.py:8-10,89-90`) ; dev et prod sont en `detect` (`infra/envs/prod/bff/terraform.tfvars:11`) ; latence mesurée de STANDARD : 405 ms en médiane, 549 ms au p95 (`docs/adr/0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md:45-48,148`) ; 3 s retirés du budget de lecture du Runtime pour ce filtre (`infra/modules/bff/main.tf:123-125`).
- **Impact :** chaque question attend ~0,4 s (jusqu'à 2 s si le filtre est lent) pour un verdict qui n'est que journalisé, et l'agent perd 3 s de budget. C'est une sérialisation inutile tant que le mode reste `detect`, ce que l'ADR prévoit durablement.
- **Recommandation :** en mode `detect`, lancer `apply_guardrail` dans un fil (`concurrent.futures.ThreadPoolExecutor`, déjà dans la bibliothèque standard) en même temps que `invoke_agent_runtime`, puis journaliser le verdict à la fin ; ne garder l'appel en série qu'en mode `block`. Rendre alors au Runtime les 3 s de marge en mode `detect`.
- **Solution alternative :** aucune nécessaire ; la correction est locale au BFF.

### [Low] PERF-F3 — Délais dupliqués en littéraux entre couches
- **Statut :** toujours ouvert.
- **Preuves :** `origin_read_timeout = 30 # = timeout de la Lambda` (`infra/modules/frontend/main.tf:170`) ; le module BFF accepte jusqu'à 60 s (« CloudFront attend 60 s au plus », `infra/modules/bff/variables.tf:34-42`) ; l'alarme p95 repose sur `function_timeout_seconds` (30 par défaut), que la couche observability n'alimente pas (`infra/layers/observability/main.tf:57-78`).
- **Impact :** porter le BFF à 45 s pour absorber PERF-F7 laisserait CloudFront couper à 30 s (504) et l'alarme resterait à 20 s.
- **Recommandation :** publier le délai dans le contrat du BFF et le réutiliser pour `origin_read_timeout` et `function_timeout_seconds`, ou limiter la validation à 30 s.
- **Solution alternative :** aucune nécessaire.

### [Low] PERF-F5 — Lambda d'outils non surveillée, latence du Runtime non suivie, aucun test de charge
- **Statut :** partiellement corrigé (alarmes AgentCore, ADR-0095).
- **Preuves :** les alarmes Lambda et le tableau de bord ne portent que sur `var.function_name`, la fonction publique (`infra/modules/observability/main.tf:88,92-107,182-213,476-488`) ; aucune alarme `rag-*-tools` dans l'inventaire (`contexte/aws/alarmes.json`). L'alarme `agentcore-throttles` couvre le Runtime et la Gateway, pas la Lambda cible (`infra/modules/observability/main.tf:356-398`). Lambda d'outils à 256 Mo « parce qu'elle ne fait que des appels réseau », jamais mesurée (`infra/modules/rag-tools/variables.tf:28-32`). Aucune métrique de latence du Runtime (`Latency` d'`AWS/Bedrock-AgentCore`) au tableau de bord. Aucun test de charge.
- **Impact :** une limitation de la Lambda d'outils finit en 503 (`src/rag_app/gateway.py:120-121`) et n'est vue que comme `upstream_unavailable`, sans cause. Une dérive de la latence du Runtime passe inaperçue tant qu'elle reste sous 20 s.
- **Recommandation :** second jeu d'alarmes `Throttles` et `Duration` p95 sur la Lambda d'outils ; widgets `Latency` et `Invocations` du Runtime ; test de charge léger (quelques requêtes par seconde, sessions neuves et réutilisées) consigné dans un ADR.
- **Solution alternative :** Lambda Insights sur les deux Lambda. Avantages : CPU et mémoire complets. Inconvénients : couche d'extension et coût CloudWatch. Effort : S. Impact croisé : coûts (+/−), exploitation (+).

### [Low] PERF-F8 — Le surcoût de latence des sauts n'est ni mesuré ni suivi par saut
- **Statut :** toujours ouvert.
- **Preuves :** aucune mesure par saut dans la reconstruction (ADR-0089 à ADR-0101) ; le Runtime et les outils journalisent `latency_ms` (`src/rag_app/service.py:108`, `src/rag_tools/handler.py:71-72`) mais aucun filtre de métrique ne les exploite (`infra/modules/observability/main.tf:55-67`) ; `docs/exploitation.md:93-98` donne des requêtes Logs Insights qui affichent `latency_ms` sans percentile.
- **Impact :** on ne sait pas quelle part des ~10 s de démarrage ou du temps à chaud vient du BFF, du filtre, du Runtime, de la Memory, de la Gateway (Cedar) ou des outils.
- **Recommandation :** requête Logs Insights sur les spans (p50 et p95 par nom de span, à froid et à chaud) ajoutée à `docs/exploitation.md` ; métriques `AgentLatency` et `ToolLatency` par filtre de métrique.
- **Solution alternative :** aucune nécessaire ; les traces existent déjà.

### [Low] PERF-F10 — Relecture de la mémoire : tous les événements de la session relus à chaque question ; effacement un événement à la fois ; écriture synchrone
- **Statut :** toujours ouvert.
- **Preuves :** `_events` pagine tous les événements avec leur contenu (`src/rag_app/memory.py:32-40`), filtrés ensuite sur 1 h et 5 échanges (`:42-46`) ; `forget` appelle `DeleteEvent` une fois par événement (`:63-69`) ; `remember` est synchrone avant le retour (`src/rag_app/runtime.py:76-80`).
- **Impact :** latence et volume lus croissent avec l'âge de l'onglet ; « Nouvelle conversation » fait N appels successifs ; un aller-retour de plus avant chaque réponse. Effet faible au trafic d'une démo.
- **Recommandation :** borner la lecture (une page, arrêt hors fenêtre) ; enregistrer l'échange en tâche de fond (`add_async_task` du SDK) ; renouveler l'identifiant de session au-delà d'une heure d'inactivité.
- **Solution alternative :** aucune nécessaire.

### [Low] PERF-F11 — Client MCP sans réutilisation de connexion
- **Statut :** toujours ouvert.
- **Preuves :** `urllib.request.urlopen` à chaque requête JSON-RPC, donc une poignée de main TLS par `tools/call` (`src/rag_app/gateway.py:54-58`).
- **Impact :** quelques dizaines de millisecondes par appel d'outil, multipliées par les appels parallèles.
- **Recommandation :** connexion persistante (`urllib3.PoolManager`, déjà présent avec botocore).
- **Solution alternative :** aucune nécessaire.

### [Low] PERF-F15 — La règle « plafond des outils = réservation du BFF × appels simultanés » est écrite en commentaire dans trois couches, mais rien ne la vérifie
- **Preuves :** `RAG_MAX_TOOL_CONCURRENCY = "2"` en dur pour tous les environnements (`infra/layers/agent/main.tf:138-139`) ; réservations fixées séparément dans `infra/envs/{dev,prod}/bff/terraform.tfvars` et `infra/envs/{dev,prod}/tools/terraform.tfvars` (`infra/envs/prod/bff/terraform.tfvars:5`, `infra/envs/prod/tools/terraform.tfvars:4-6`) ; aucune vérification dans `scripts/check_layer_identity.py` ni par un contrat SSM.
- **Impact :** relever la réservation du BFF de prod à 3 sans toucher aux outils réintroduit PERF-F9 (troisième appel limité, question en 503), sans échec de plan ni de CI.
- **Recommandation :** publier la réservation du BFF dans son contrat SSM et calculer celle des outils dans la couche `tools` (`bff × max_tool_concurrency`), ou ajouter une `check` Terraform ou un contrôle dans `pull-request.yml`. Renvoi : Scalabilité (11).
- **Solution alternative :** aucune nécessaire.

### [Low] PERF-F4 — Pas de cache pour les questions d'exemple fixes
- **Statut :** toujours ouvert.
- **Preuves :** trois exemples fixes (`web/index.html:34-36`) ; `/api/*` jamais en cache (`infra/modules/frontend/main.tf:21-23,186-197`).
- **Impact :** chaque clic déclenche tout le parcours, souvent avec un démarrage à froid de ~10 s, pour une réponse quasi déterministe (température 0, corpus statique).
- **Recommandation :** réponses aux exemples pré-calculées à chaque déploiement d'image et servies comme fichiers statiques.
- **Solution alternative :** aucune nécessaire.

### [Info] PERF-F14 — Le banc de recherche difficile n'est pas une porte de la CI
- **Preuves :** `evaluate_retrieval.py` sait échouer sous un seuil (`scripts/evaluate_retrieval.py:89,135-137`) mais n'est appelé ni par `deploy-dev` ni par `deploy-prod` (`.github/workflows/deploy-dev.yml:196,202`, `.github/workflows/deploy-prod.yml:75,146-147`) ; la porte de référence ne vérifie la recherche que sur le jeu facile (`evaluate.py:145`, 14 questions) ; la réindexation de la prod se fait par copie depuis la dev (`.github/workflows/deploy-prod.yml:101-111`, `docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:31-32`).
- **Impact :** une régression de la recherche sur les paraphrases (nouveaux extraits sans contexte, changement de modèle d'embedding) ne serait vue que par une mesure manuelle. Le gain d'ADR-0101 n'est pas protégé automatiquement.
- **Recommandation :** ajouter `evaluate_retrieval.py <env> --min-hit-k 0.95` aux portes (coût : ~100 embeddings, quelques fractions de centime), au moins dans `deploy-prod` après la copie des vecteurs.

### [Info] PERF-F12 — Coût en latence d'ADOT non mesuré
- **Statut :** toujours ouvert.
- **Preuves :** `CMD ["opentelemetry-instrument", "python", "-m", "rag_app.runtime"]` (`Dockerfile.runtime:45-47`).
- **Impact :** part inconnue du démarrage à froid de ~10 s (PERF-F7).
- **Recommandation :** mesurer une fois le démarrage avec et sans `opentelemetry-instrument` (même image, autre `CMD`), consigner dans ADR-0085.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| PERF-01 | Type de calcul adapté et correctement dimensionné | Partial | Serverless ARM64 vérifié en direct (`contexte/aws/lambda.json`), `Dockerfile.runtime:14-35` ; modèles choisis sur mesure (`APPRENTISSAGE.md:2483-2487`, ADR-0037, ADR-0038). Mais démarrage à froid de ~10 s par session non atténué (PERF-F7), Lambda d'outils jamais mesurée (PERF-F5). PERF02-BP04 |
| PERF-02 | Stockage adapté aux modes d'accès | Met | S3 Vectors par clé ou par similarité (`src/rag_tools/tools.py:107-148`), index enrichi à l'ingestion (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:26-29`) ; AgentCore Memory (`src/rag_app/memory.py:25-69`) ; S3 + CloudFront pour la page (`infra/modules/frontend/main.tf:175-183`) |
| PERF-03 | Requêtes et index sans N+1, balayage complet ni partition chaude | Partial | Lecture par clé, clés en cache, `topK` borné (`src/rag_tools/tools.py:107-131,145-147`) ; relecture complète de la session et effacement un par un (PERF-F10, `src/rag_app/memory.py:32-46,63-69`) |
| PERF-04 | Cache là où il est utile, avec invalidation | Partial | CDN et invalidation (`infra/modules/frontend/main.tf:17-19,175-183`, `scripts/invalidate-web.sh`) ; clés gardées 5 min (`src/rag_tools/tools.py:22,107-120`) ; graphe par microVM (`src/rag_app/service.py:27-43`). Aucun cache des exemples (PERF-F4) |
| PERF-05 | Asynchrone ou par lots pour le travail coûteux | Met | Contextes calculés une fois, versionnés, ingestion par lots (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:27-29`, `src/rag_app/ingest.py`) ; export ADOT par lots (ADR-0085). Écriture mémoire synchrone : PERF-F10 (Low) |
| PERF-06 | Délais, connexions et tailles de charge réglés | Partial | Délais explicites (`src/rag_app/config.py:41-43`, `src/rag_bff/guardrail.py:53`, `infra/modules/bff/main.tf:123-125`), corps ≤ 4 Kio (`src/rag_bff/handler.py:34,87-88`). Cascade sans échéance (PERF-F1), littéraux (PERF-F3), MCP sans réutilisation (PERF-F11) |
| PERF-07 | Concurrence et parallélisme utiles, sans sérialisation inutile | Partial | Outils parallèles bornés (`src/rag_app/agent.py:151-152`, PERF-F9 corrigé) ; premier outil imposé (`src/rag_app/agent.py:68-72,126-128`). Filtre d'attaques sérialisé sans effet en mode détection (PERF-F13, `src/rag_bff/handler.py:141-149`) |
| PERF-08 | Contenu et données proches des utilisateurs | Met | eu-west-3, profils `eu.` (`infra/layers/agent/variables.tf:32-36`) ; reranker inter-régions écarté (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:40`) ; `PriceClass_All` (`infra/layers/edge/main.tf:43`), HTTP/3, IPv6 (`infra/modules/frontend/main.tf:149-150`) |
| PERF-09 | Objectifs de performance définis et mesurés | Partial | Mesure : `latency_ms` (`src/rag_bff/handler.py:180-181`, `src/rag_app/service.py:108`), alarme p95 (`infra/modules/observability/main.tf:199-213`), `guardrail_ms` (`src/rag_bff/guardrail.py:39-41`). Aucun objectif, alarme calée sur le timeout, aucune décomposition par saut (PERF-F2, PERF-F8). PERF05-BP01 |
| PERF-10 | Tests de charge ou bancs d'essai | Partial | Bancs : recherche 50 questions (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:11-17`, `scripts/evaluate_retrieval.py`), latence du filtre médiane/p95 (`docs/adr/0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md:45-48`), modèles (`APPRENTISSAGE.md:2483-2487`). Aucun test de charge (PERF-F5). PERF05-BP04, PERF08-BP04 |
| PERF-11 | Utilisation des ressources surveillée | Partial | BFF et AgentCore (erreurs, limitations, sessions) : `infra/modules/observability/main.tf:92-213,270-440`, `contexte/aws/alarmes.json`. Lambda d'outils et latence du Runtime non suivies (PERF-F5) |
| PERF-12 | Consommation bornée | Met | `src/rag_bff/handler.py:34,87-88` ; `infra/layers/agent/main.tf:135-139` ; `src/rag_app/config.py:61-62,71-76` ; `src/rag_tools/tools.py:19-21,54-59` ; `contexte/aws/lambda-concurrence.txt` |

Calcul : poids applicables = 12,5 ; crédits = 0,75 (PERF-01) + 1,5 + 0,75 + 0,5 + 1 + 0,5 + 0,5 + 0,5 + 0,5 + 0,25 + 0,5 + 1 = 8,25 → **66/100** → maturité **3 (Defined)**.
Score inchangé : la correction de PERF-F9 et la mise sous surveillance d'AgentCore sont réelles, mais ne font franchir un cran à aucun critère. PERF-07 reste Partial à cause d'une nouvelle sérialisation (PERF-F13), PERF-11 parce que la Lambda d'outils reste aveugle, PERF-09 faute d'objectif. Les bancs de la reconstruction (recherche, filtre) renforcent PERF-10 sans le rendre Met, faute de test de charge.

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | Définir un SLO (première question, questions suivantes), en tirer une métrique de `latency_ms`, y caler l'alarme ; agréger la durée dans `evaluate.py` et ajouter un seuil à `--gate` (PERF-F2) | S |
| P1 | Échéance par invocation dans le Runtime, délai MCP sous le budget restant, pas de `remember` après dépassement ; chaîne des délais documentée et testée (PERF-F1) | M |
| P1 | Décomposer le démarrage à froid (~10 s) par les spans, avec et sans ADOT ; session gardée en mémoire de la page sans stockage ; « Nouvelle conversation » sans changer de microVM (PERF-F7, PERF-F12) | M |
| P2 | Appeler le filtre d'attaques en parallèle de l'agent en mode détection, et rendre les 3 s au Runtime (PERF-F13) | S |
| P2 | Alarmes `Throttles` et `Duration` p95 sur la Lambda d'outils ; latence du Runtime au tableau de bord ; métriques par saut (PERF-F5, PERF-F8) | S |
| P2 | Vérifier par l'outillage la règle de concurrence BFF × outils (PERF-F15) ; publier le délai du BFF dans son contrat (PERF-F3) | S |
| P3 | `evaluate_retrieval.py --min-hit-k` dans les portes de déploiement (PERF-F14) | S |
| P3 | Borner la relecture de la mémoire et écrire en tâche de fond (PERF-F10) ; connexion MCP persistante (PERF-F11) ; réponses pré-calculées des exemples (PERF-F4) ; test de charge léger (PERF-F5) | S |

## Notes et hypothèses

- **AWS en lecture seule** : les appels directs (`cloudwatch get-metric-statistics` sur les durées et limitations des Lambda) ont échoué le 2026-12-03, le jeton SSO du profil `rag-dev` ayant expiré (aucune connexion interactive possible ici). Les constats en direct s'appuient donc sur l'instantané du pack de contexte du 2026-12-02 (`contexte/aws/lambda.json`, `lambda-concurrence.txt`, `alarmes.json`, `agentcore-*.json`). Aucune percentile de latence réelle n'a pu être lue : la confiance reste « medium ».
- Le chiffre de ~10 s de démarrage vient du projet lui-même (ADR-0094, commentaire de `web/app.js`), pas d'une mesure consignée avec méthode ; il est traité comme un ordre de grandeur.
- Les mesures de recherche (Hit@4 49/50, MRR 0,94) sont celles d'ADR-0101 (dev) et de l'inventaire (prod, 2026-12-02) ; le jeu de 50 questions a été écrit par l'agent de code, limite reconnue par l'ADR (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:52`).
- Le parallélisme de `ToolNode` et le respect de `max_concurrency` n'ont pas été relus dans les sources de LangGraph pour cet audit (vérifiés au précédent) ; la correction de PERF-F9 est jugée sur la configuration et l'ADR-0090.
- Contexte non compté comme un oubli : démo à faible trafic, une seule région (ADR-0030), filtre en détection voulu (ADR-0096).
- Analyseurs : checkov (0 échec), tflint (0 alerte), ruff (0 alerte) ; aucun ne porte directement sur ce pilier.
