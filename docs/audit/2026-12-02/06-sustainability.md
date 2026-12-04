# Durabilité (Sustainability) — Audit

**Score :** 83/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui
**Score précédent (2026-10-23) :** 81/100 → **actuel :** 83/100

## Charte et périmètre
Ce pilier évalue l'impact environnemental de la charge de travail : utilisation élevée des ressources réservées, absence de ressources allumées à vide, matériel et logiciels sobres (ARM/Graviton, serverless, modèles dimensionnés à la tâche), minimisation et cycle de vie des données, traitements bornés, choix de région, journaux proportionnés.
Hors périmètre : le coût en dollars (pilier **05 Optimisation des coûts**, fortement corrélé, renvois par identifiant sans double notation) et la performance brute (pilier **04 Efficacité des performances**).

Ré-audit différentiel au commit `3e78d33d5f74` (branche `docs/e3-documentation` = `develop` + documentation E3), après la reconstruction A → E : dev **et** prod en service sur AgentCore depuis le 2026-12-01, ancienne Lambda et LangFuse retirés (ADR-0089). Périmètre lu : `infra/modules/agent-runtime/`, `infra/layers/agent/`, `infra/modules/bff/`, `infra/account/main.tf`, `src/rag_bff/` (handler et filtre), `src/rag_app/` (config, agent, contexts), `web/`, `scripts/env.sh`, `scripts/everything.sh`, `.github/workflows/` (les trois), `redteam/`, `evaluate.py`, `scripts/evaluate_adversarial.py`, `pyproject.toml`, ADR-0090, 0093, 0099, 0100, 0101, et le pack de contexte `docs/audit/2026-12-02/contexte/`.

Mode : statique + AWS en lecture seule (`rag-dev`, eu-west-3), le 2026-12-02 : `logs describe-log-groups`, `xray get-trace-segment-destination`, `xray get-indexing-rules`, `bedrock-agentcore-control get-agent-runtime`, `get-memory`, `list-online-evaluation-configs`, `s3api get-bucket-lifecycle-configuration`, `list-objects-v2`, `ecr get-lifecycle-policy`, `describe-images`.

Ancrage documentaire :
- SUS01-BP01 (région) : https://docs.aws.amazon.com/wellarchitected/latest/sustainability-pillar/sus_sus_region_a2.html
- SUS02-BP01 (capacité alignée sur la demande, serverless) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus_sus_user_a2.html
- SUS 3 (logiciel et architecture : retirer le travail sans valeur) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus-03.html
- SUS 4 (gestion des données : cycle de vie, conservation) : https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/sus-04.html
- SUS05-BP01 (minimum de matériel, dimensionnement) : https://docs.aws.amazon.com/wellarchitected/latest/framework/sus_sus_hardware_a2.html
- SUS05-BP02 (types de matériel au moindre impact, Graviton) : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sus_sus_hardware_a3.html
- GENSUS03 (modèles plus petits, inférence optimisée) : https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gensus03.html
- AGENTCOST02 (réponses et raisonnements répétés servis par un cache) : https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentcost02.html
- `StopRuntimeSession` (arrêt immédiat d'une session, cas « fin voulue par l'utilisateur »), vérifié par le serveur MCP de documentation AWS : https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-stop-session.html
- Cohere Embed v4 (dimensions de sortie de 256 à 1536) : https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-embed-v4.html

## Différentiel avec le 2026-10-23

| id | sévérité (2026-10-23) | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| SUS-F1 | Medium | Aucun cache des réponses, même pour les 3 questions d'exemple | Toujours ouvert | `web/index.html:33-36` (trois questions fixes) ; `web/app.js:238` (un clic soumet la question) ; `src/rag_bff/handler.py:141-149` (filtre puis Runtime à chaque question), `src/rag_bff/handler.py:71` (`cache-control: no-store`). Aucun cache dans `src/rag_app/`, `src/rag_bff/`, `src/rag_tools/`. Désormais vrai dans **deux** environnements servis. |
| SUS-F2 | Low | Mémoire Lambda surdimensionnée | Sans objet (déjà clos) | Ancienne Lambda retirée (ADR-0089) ; BFF et outils à 256 Mo en dev et en prod (`contexte/aws/lambda.json`). |
| SUS-F3 | Low | Région choisie sans critère de durabilité | Toujours ouvert | `docs/adr/0030-region-aws-paris-eu-west-3.md` : aucune occurrence de « durabilité » ni de « carbone ». |
| SUS-F4 | Low | Travail de CI recalculé ou installé sans nécessité | Partiellement corrigé | Corrigé : `deploy-dev` ignore la documentation (`.github/workflows/deploy-dev.yml:21`), ne construit une image que si les fichiers de l'image changent et si elle manque (`deploy-dev.yml:80,98-101`), en ARM natif (`deploy-dev.yml:60`) ; les 16 couches planifiées existent toutes (plus de plan « absent »). Ouvert : 16 plans par commit de PR sans filtre de chemins (`.github/workflows/pull-request.yml:6-8,70-71`), y compris pour une PR de documentation seule ; évaluation du candidat (14 + 37 questions à l'agent) à chaque push de code sur `develop`, même si ni l'image ni la configuration de l'agent n'ont changé (`deploy-dev.yml:171-202`) ; `uv sync --frozen` installe tous les groupes (`deploy-dev.yml:189`, `pyproject.toml:42`). |
| SUS-F5 | Info | Embedding à chaque recherche exacte d'article | Corrigé (déjà clos) | `get_article` lit par clé (`src/rag_tools/tools.py`). |
| SUS-F6 | Info | Dimension d'embedding maximale (1536) sans comparaison | Toujours ouvert | `infra/layers/data/variables.tf:24-27` (`default = 1536`) ; le banc E2 (ADR-0101) n'a pas mesuré de dimension réduite. |
| SUS-F7 | Low | Sessions du Runtime gardées 300 s après chaque question ; sessions abandonnées non arrêtées | Toujours ouvert, **relevé à Medium** | Live : `idleRuntimeSessionTimeout = 300`, `maxLifetime = 3600` sur `rag_dev_agent` et `rag_prod_agent` (`get-agent-runtime`) ; mesure du projet : **80 % de la mémoire facturée pendant les 300 s d'inactivité** (`docs/adr/0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md:11`) ; le BFF n'a toujours que `InvokeAgentRuntime` (`infra/modules/bff/main.tf:76-81`) et `forget` réveille la session abandonnée (`src/rag_bff/handler.py:138-139`, `web/app.js:195-210`). |
| SUS-F8 | Low | Scripts de cycle de vie inadaptés à la transition | Corrigé | `scripts/everything.sh:206` (image de l'agent reconstruite depuis `infra/envs/*/agent/terraform.tfvars`), `scripts/everything.sh:146` (`state rm module.agent_registry`), `scripts/env.sh:124,185` (couches AgentCore seulement, plus de couche `app`) ; ADR-0090. |
| SUS-F9 | Info | Pendant la suspension de Bedrock, chaque question réveille toute la chaîne | Corrigé | Le coupe-circuit refuse aussi `InvokeAgentRuntime` au rôle du BFF, qui répond 503 « en pause » sans réveiller de microVM (`src/rag_bff/handler.py:160-163`, `docs/adr/0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md:18-19,37`), testé de bout en bout (`docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md:25,55`). Reste mineur : la page n'exploite pas `Retry-After` (aucune occurrence dans `web/app.js`). |
| SUS-F10 | Info | Conservation de `aws/spans` (30 jours) hors du code | Corrigé | `scripts/env.sh:165-170` règle 7 jours à chaque `up` ; live : `aws/spans` à 7 jours (`logs describe-log-groups`). Réglé par script, pas par Terraform ; voir SUS-F11 pour le groupe voisin. |

Bilan : 3 corrigés (F8, F9, F10), 1 partiellement corrigé (F4), 4 toujours ouverts (F1, F3, F6, F7), F2 et F5 déjà clos ; 1 nouveau constat (SUS-F11).

## Ce que la reconstruction apporte au pilier
- **Extraits enrichis générés une seule fois et versionnés** : le contexte de chaque extrait est écrit par Haiku à température 0, versionné dans `data/chunk_contexts.json`, et seuls les contextes manquants sont générés ; une réindexation n'appelle pas le LLM. Le gain de recherche (Hit@4 46 → 49/50) ne coûte **rien par question**, alors que le reranker écarté ajoutait un appel inter-régions (Francfort) à chaque question pour un Hit@4 inchangé. _Preuves : `src/rag_app/contexts.py:11-12,46`, `docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:15-17,20,27,34,40,43,49`._
- **Vecteurs de la prod copiés depuis la dev, pas recalculés** : `deploy-prod` ne copie que dans un index vide, sans Bedrock ; `env.sh down` ne détruit jamais la couche `data` pour ne pas recalculer les vecteurs. _Preuves : `.github/workflows/deploy-prod.yml:100-111`, `scripts/env.sh:12-14`._
- **Une image construite une fois, servie partout** : la prod déploie l'image que la dev a construite et évaluée (même `image_tag = "fc7d1249601e"`), sans reconstruction. _Preuves : `infra/envs/prod/agent/terraform.tfvars`, `infra/envs/dev/agent/terraform.tfvars`, `docs/adr/0099-prod-agentcore-racines-et-promotion.md:54`._
- **Évaluations proportionnées** : les portes de la CI sont déterministes (motifs, citations ; aucun juge LLM) ; AgentCore Evaluations (juges LLM) ne tourne qu'à chaque release prod, sur la dev ; aucune évaluation en ligne configurée (live : `list-online-evaluation-configs` vide). La red team promptfoo est lancée à la main, avec Haiku, et les 84 attaques ont été **rejouées à l'identique** plutôt que régénérées. _Preuves : `evaluate.py:118-140,209-218`, `scripts/evaluate_adversarial.py:5-11`, `docs/adr/0099-prod-agentcore-racines-et-promotion.md:14,34,58`, `redteam/promptfooconfig.yaml:15-18,28`, `redteam/RAPPORT.md` (« rejouées à l'identique »)._
- **Le coupe-circuit coupe avant la microVM** : à 100 % du budget, plus rien ne tourne (ni modèle, ni microVM, ni mémoire). _Preuves : `docs/adr/0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md:18,37`._

## Points forts
- **Calcul ARM64 (Graviton) partout, construit nativement** : Runtime en image ARM64, BFF et outils en `arm64` en dev et en prod, image construite sur un exécuteur ARM sans émulation. _Preuves : `infra/modules/bff/main.tf:113`, `contexte/aws/lambda.json` (4 fonctions `arm64`), `.github/workflows/deploy-dev.yml:60,107`, `infra/modules/agent-runtime/variables.tf:23`._
- **Rien d'allumé au repos** : aucune concurrence provisionnée (seulement des plafonds réservés de 1 à 4), Runtime à la session avec arrêt après 300 s, mode réseau `PUBLIC` sans NAT. _Preuves : `contexte/aws/lambda-concurrence.txt`, `infra/modules/agent-runtime/main.tf:162-175`, live `get-agent-runtime` (`networkMode = PUBLIC`)._
- **Modèle le plus petit qui satisfait la qualité** : Haiku 4.5 par profil `eu.`, aussi pour la génération des contextes et la red team. _Preuves : `infra/layers/agent/variables.tf:32-35`, `src/rag_app/contexts.py:14`, `redteam/promptfooconfig.yaml:16`._
- **Traitements bornés** : corps ≤ 4096 octets, question ≤ 500 caractères, `max_output_tokens` 800, 10 étapes de graphe au plus, 2 appels d'outils simultanés au plus, mémoire relue sur 1 h et 5 échanges, aucune nouvelle tentative côté BFF (« une question coûte des appels au modèle »), nouvelles tentatives de la page limitées aux 429 où la fonction n'a pas tourné. _Preuves : `src/rag_bff/handler.py:34,54-59`, `src/rag_app/config.py:34,58-59,71-77`, `src/rag_app/agent.py:151-152`, `web/app.js:95-98`._
- **Minimisation des données (vérifiée en direct)** : mémoire de conversation à 7 jours sans stratégie d'extraction, dev et prod ; journaux du Runtime à 7 jours (dev, contenu tracé) ou 14 (prod), Lambda à 14, `aws/spans` à 7 ; piste CloudTrail expirée à 90 jours ; anciennes versions de l'état expirées à 90 jours ; ECR : images sans étiquette supprimées après 1 jour, 10 au plus. _Preuves : live `get-memory` (`eventExpiryDuration = 7`, `strategies = []`), `logs describe-log-groups`, `s3api get-bucket-lifecycle-configuration` (`rag-cloudtrail-…`, `rag-tfstate-…`), `ecr get-lifecycle-policy rag-agent` ; `infra/layers/agent/main.tf:118`._
- **Observabilité proportionnée** : métriques EMF d'ADOT coupées, pas de copie OTLP des journaux, 1 % des traces indexées (live `get-indexing-rules`), contenu masqué en prod. _Preuves : `infra/layers/agent/main.tf:76-85`, live `xray get-indexing-rules` (`DesiredSamplingPercentage = 1.0`)._
- **Cycle de vie complet de nouveau fiable** : `everything.sh` reconstruit l'image de l'agent et supprime son registre (SUS-F8 corrigé). _Preuves : `scripts/everything.sh:146,206`, ADR-0090._

## Faiblesses et constats

### [MEDIUM] SUS-F7 : Sessions du Runtime gardées 300 s en mémoire après chaque question, sessions abandonnées non arrêtées (toujours ouvert, relevé de Low à Medium)
- **Preuves :** live `bedrock-agentcore-control get-agent-runtime` : `idleRuntimeSessionTimeout = 300`, `maxLifetime = 3600` pour `rag_dev_agent` et `rag_prod_agent` ; `infra/modules/agent-runtime/variables.tf:58-62` (valeur par défaut, jamais surchargée par `infra/layers/agent/` ni par les `terraform.tfvars`) ; **mesure du projet** : « à 80 % de la mémoire facturée pendant les 300 s d'inactivité » (`docs/adr/0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md:11`) ; « Nouvelle conversation » appelle `forget` sur la session abandonnée (`web/app.js:195-210`, `src/rag_bff/handler.py:138-139`), qui la réveille ou la prolonge, puis aucune demande d'arrêt : le rôle du BFF n'a que `InvokeAgentRuntime` (`infra/modules/bff/main.tf:76-81`). `StopRuntimeSession` existe et vise précisément la fin voulue par l'utilisateur (https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-stop-session.html).
- **Impact :** la supposition de l'audit précédent est maintenant mesurée : quatre cinquièmes de la mémoire réservée par une session sont de l'attente. C'est la principale ressource réservée de l'architecture hors inférence, et elle existe désormais dans deux environnements servis. Anti-schéma SUS05-BP01 et SUS02-BP01. Impact absolu faible au volume d'une démo, d'où Medium et non High.
- **Recommandation :** mesurer dans les journaux du BFF l'écart entre deux questions d'une même session ; abaisser `idle_session_timeout_s` (120 à 180 s) si les suites arrivent avant ; après `forget`, appeler `StopRuntimeSession` sur la session abandonnée (droit `bedrock-agentcore:StopRuntimeSession` limité à ce Runtime et à l'endpoint `live`).
- **Solution alternative :** faire de « Nouvelle conversation » un simple changement d'identifiant côté page, et laisser la session abandonnée s'arrêter d'elle-même avec un délai d'inactivité abaissé ; l'effacement de la mémoire passerait alors par un appel direct à AgentCore Memory depuis le BFF.
  - Avantages : plus aucun réveil de microVM pour effacer ; un appel de moins.
  - Inconvénients : un droit sur la mémoire de plus pour le BFF ; la promesse d'effacement immédiat (ADR-0084) doit être maintenue autrement.
  - Effort : S (réglage et arrêt) ; M (alternative).
  - Impact sur les autres piliers : cost-optimization +, performance-efficiency − (plus de démarrages à froid si le délai est trop bas), security neutre.
- Renvois : cost-optimization (à noter dans un seul pilier s'il est aussi relevé), performance-efficiency (démarrage à froid).

### [MEDIUM] SUS-F1 : Aucun cache des réponses, même pour les questions d'exemple proposées par la page (toujours ouvert)
- **Preuves :** `web/index.html:33-36` (trois boutons de questions fixes), `web/app.js:238` (un clic soumet la question), `src/rag_bff/handler.py:141-149` (filtre `ApplyGuardrail`, puis Runtime, à chaque question), `src/rag_bff/handler.py:71` (`cache-control: no-store`) ; aucun cache dans `src/rag_app/`, `src/rag_bff/` ni `src/rag_tools/`.
- **Impact :** une question d'exemple au premier tour d'une session, sans historique, a la même réponse pour tous les visiteurs ; elle consomme pourtant un appel au filtre, une microVM gardée 300 s (SUS-F7), la mémoire, la Gateway, un embedding, une requête S3 Vectors et au moins deux appels au LLM, en dev comme en prod. Anti-schéma AGENTCOST02 et SUS 3. Faible en absolu.
- **Recommandation :** servir les trois questions d'exemple, au premier tour, à partir de réponses pré-calculées par la CI (fichier JSON statique produit au moment de la bascule, versionné avec l'image, servi par CloudFront) ; mesurer ensuite la part de questions répétées dans les journaux du BFF.
- **Solution alternative :** cache applicatif dans le BFF, à clé normalisée et versionnée (image, prompt, index), dans DynamoDB à la demande avec TTL, limité aux questions sans historique.
  - Avantages : couvre aussi les questions libres répétées ; évite microVM, Gateway et modèle ; latence réduite.
  - Inconvénients : un composant et un droit IAM de plus ; versionnement de la clé ; l'échange n'entre pas dans la mémoire sans écriture supplémentaire.
  - Effort : M (S pour la variante statique).
  - Impact sur les autres piliers : cost-optimization +, performance-efficiency +, reliability + (exemples servis pendant une pause), security neutre (corpus public).

### [LOW] SUS-F4 : Travail de CI recalculé sans nécessité (partiellement corrigé)
- **Preuves :** PR : 16 plans à chaque commit, sans filtre de chemins (`.github/workflows/pull-request.yml:6-8,70-71`), chacun initialisant le fournisseur AWS (≈ 700 Mo selon `pull-request.yml:46-47`), y compris pour une PR qui ne touche que `docs/`. Déploiement : l'évaluation du candidat (14 questions de référence et 37 du jeu adversarial, posées à l'agent) tourne à chaque push de code, sans tester si l'image, la configuration de l'agent ou l'index ont changé (`.github/workflows/deploy-dev.yml:171-202`) ; `uv sync --frozen` installe tous les groupes par défaut (`deploy-dev.yml:189`, `pyproject.toml:42`). Progrès : `paths-ignore` sur la documentation (`deploy-dev.yml:21`), image reconstruite seulement si elle manque (`deploy-dev.yml:80,98-101`).
- **Impact :** 16 exécuteurs et plusieurs Go téléchargés par commit de PR, et ≈ 51 exécutions de l'agent (plus de 100 appels au LLM) pour un candidat identique au service, par exemple après un changement de `tests/` ou de `scripts/`. Faible en absolu, récurrent (SUS 3).
- **Recommandation :** `paths` ou `paths-ignore` sur `pull-request.yml` (au moins la documentation) et matrice calculée par un job de détection des couches touchées ; dans `deploy-dev`, sauter l'évaluation si la version de « live » n'a pas changé après l'apply de `agent` (la sortie `live_version` existe déjà) ; `uv sync --frozen --no-default-groups --group …` limité au nécessaire.
- **Solution alternative :** aucune autre nécessaire.

### [LOW] SUS-F11 : Groupe `/aws/application-signals/data` sans aucune conservation, hors du code et de l'inventaire (nouveau)
- **Preuves :** live `logs describe-log-groups` : `/aws/application-signals/data`, `retentionInDays` absent (conservation illimitée), 244 801 octets, créé le 2026-11-30 avec l'activation de Transaction Search ; X-Ray y est autorisé à écrire (`infra/account/main.tf:181-188`). Ni Terraform ni `scripts/env.sh:165-170` (qui ne règle que `aws/spans`) ne fixent sa conservation ; l'inventaire de `scripts/everything.sh:88` (préfixes `/aws/lambda/rag-`, `/aws/bedrock-agentcore`, `aws/spans`) ne le voit pas.
- **Impact :** le seul groupe de journaux du compte qui grossit sans limite ; il survit à `everything.sh down` sans être signalé. Volume très faible (moins de 250 Ko), d'où la sévérité basse ; c'est un écart à SUS 4 et à la promesse de conservation courte des traces (ADR-0090).
- **Recommandation :** dans `env.sh up`, à côté de `aws/spans`, régler `/aws/application-signals/data` à 7 jours ; ajouter le préfixe `/aws/application-signals` à l'inventaire de `everything.sh`. Mieux : un `terraform_data` idempotent dans la couche `account` pour les deux groupes créés par X-Ray.
- Renvois : security (conservation des données de traces), operational-excellence (inventaire).

### [LOW] SUS-F3 : Région choisie sans critère de durabilité (toujours ouvert)
- **Preuves :** `docs/adr/0030-region-aws-paris-eu-west-3.md` (critères : public français, latence, disponibilité des modèles ; aucun critère carbone).
- **Impact :** SUS01-BP01. La résidence UE est légitime et les profils `eu.` répartissent déjà l'inférence en Europe ; écart réel limité.
- **Recommandation :** ajouter à ADR-0030 une ligne « durabilité » comparant les régions UE qui offrent AgentCore, Bedrock et S3 Vectors. Documenter, pas forcément changer.
- **Solution alternative :** aucune nécessaire.

### [INFO] SUS-F6 : Dimension d'embedding maximale (1536) sans comparaison avec les dimensions réduites (toujours ouvert)
- **Preuves :** `infra/layers/data/variables.tf:24-27` ; le banc E2 compare reranker et extraits enrichis, pas la dimension (`docs/adr/0101-recherche-extraits-enrichis-reranker-ecarte.md:13-17`) ; Cohere Embed v4 accepte 256 à 1536 dimensions.
- **Impact :** marginal avec 146 vecteurs.
- **Recommandation :** le banc existe désormais (`retrieval_hard.json`, `scripts/evaluate_retrieval.py`) : mesurer Hit@4 et MRR en 512 et 1024 dimensions à la prochaine réindexation et retenir la plus petite qui ne dégrade rien.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| SUS-01 | Utilisation élevée ; retour à zéro, capacité alignée sur la demande (×1,5) | Partial | Retour à zéro et aucune capacité provisionnée : `contexte/aws/lambda-concurrence.txt`, `infra/modules/agent-runtime/main.tf:162-175`. Mais 80 % de la mémoire d'une session facturée à l'attente et sessions abandonnées non arrêtées : live `get-agent-runtime` (300 s), `docs/adr/0093-…:11` (SUS-F7) ; SUS02-BP01, SUS05-BP01 |
| SUS-02 | Calcul sobre en énergie (ARM/Graviton, serverless) (×1,5) | Met | `contexte/aws/lambda.json` (4 × `arm64`) ; `.github/workflows/deploy-dev.yml:60,107` ; `infra/layers/agent/variables.tf:32-35` (Haiku 4.5) ; SUS05-BP02, GENSUS03 |
| SUS-03 | Services managés plutôt qu'une infrastructure autogérée toujours allumée (×1,0) | Met | AgentCore Runtime, Gateway, Memory, Lambda, S3 Vectors, CloudFront (`contexte/aws/agentcore-*.json`, `s3vectors.json`) ; mode `PUBLIC` sans NAT (live `get-agent-runtime`) ; aucune instance |
| SUS-04 | Minimisation des données : conservation et cycle de vie limités, pas de duplication inutile (×1,5) | Met | Live : mémoire 7 jours sans stratégie (`get-memory`), cycles de vie S3 CloudTrail et état, ECR (`get-lifecycle-policy`) ; contextes générés une fois et versionnés (`src/rag_app/contexts.py:11-12`) ; vecteurs copiés, pas recalculés (`.github/workflows/deploy-prod.yml:100-111`) ; une image pour deux environnements ; SUS 4. Le groupe sans conservation est compté en SUS-10 (SUS-F11) |
| SUS-05 | Algorithmes efficaces et traitements bornés (×1,0) | Partial | Bornes : `src/rag_bff/handler.py:34,54-59`, `src/rag_app/config.py:34,58-59,71-77`, `src/rag_app/agent.py:151-152` ; reranker écarté (`docs/adr/0101-…:34,40`). Lacunes : pas de cache des réponses (SUS-F1), évaluation du candidat sans test de changement (SUS-F4) ; SUS 3, AGENTCOST02 |
| SUS-06 | Lots ou asynchrone plutôt que scrutation (×1,0) | Met | Aucune scrutation (`web/app.js` : un `fetch` par question, nouvelles tentatives seulement sur 429, `web/app.js:95-98`) ; pas d'évaluation en ligne continue (live `list-online-evaluation-configs` vide) ; juges LLM seulement par release (`docs/adr/0099-…:14,34`) |
| SUS-07 | Le choix de région tient compte de la durabilité (×0,5) | Partial | `docs/adr/0030-region-aws-paris-eu-west-3.md` : région paramétrable et résidence UE justifiée, sans critère carbone (SUS-F3) ; SUS01-BP01 |
| SUS-08 | Niveaux de stockage bien dimensionnés (×1,0) | Met | S3 Vectors plutôt qu'un index en mémoire (ADR-0023) ; mémoire courte seulement ; buckets minimes (live `list-objects-v2` : pages web 3 objets, 17 Ko ; état 17 objets, 1,1 Mo) ; expiration CloudTrail à 90 jours |
| SUS-09 | Environnements de test et de dev non laissés allumés à vide (×1,0) | Met | Dev entièrement serverless (`contexte/aws/lambda.json`, Runtime à la session) ; cycle de vie de démontage et reconstruction de nouveau complet (`scripts/everything.sh:146,206`, ADR-0090) ; jobs bornés (`timeout-minutes`, `.github/workflows/deploy-dev.yml:44,62,116,176`) |
| SUS-10 | Volume et conservation de l'observabilité proportionnés (×0,5) | Partial | Live : Runtime 7/14 jours, Lambda 14, `aws/spans` 7 (`logs describe-log-groups`) ; 1 % indexé (`xray get-indexing-rules`) ; EMF coupé (`infra/layers/agent/main.tf:76`). Lacune : `/aws/application-signals/data` sans conservation (SUS-F11) |

Calcul : Met = 1,5 (SUS-02) + 1,0 (SUS-03) + 1,5 (SUS-04) + 1,0 (SUS-06) + 1,0 (SUS-08) + 1,0 (SUS-09) = 7,0 ; Partial = (1,5 + 1,0 + 0,5 + 0,5) × 0,5 = 1,75 ; total 8,75 / 10,5 = **83,3, arrondi à 83** → maturité 4. Écart avec le 2026-10-23 (81) : SUS-09 repasse à Met (SUS-F8 corrigé) ; SUS-10 passe de Met à Partial (SUS-F11, groupe sans conservation constaté en direct) ; les autres verdicts sont inchangés.

## Améliorations par ordre de priorité
| priorité | action | effort |
|----------|--------|--------|
| P1 | Arrêter la session abandonnée par `StopRuntimeSession` après `forget` ; mesurer l'écart entre questions et abaisser le délai d'inactivité du Runtime (SUS-F7) | S |
| P1 | Servir les 3 questions d'exemple (premier tour) à partir de réponses pré-calculées par la CI et servies par CloudFront (SUS-F1) | S |
| P2 | Conservation de `/aws/application-signals/data` à 7 jours et préfixe ajouté à l'inventaire de `everything.sh` (SUS-F11) | S |
| P2 | Filtre de chemins sur `pull-request.yml` ; évaluation du candidat seulement si la version de l'agent change ; installation des seuls groupes utiles (SUS-F4) | S |
| P3 | Critère de durabilité dans ADR-0030 (SUS-F3) | S |
| P3 | Banc de la recherche en 512 et 1024 dimensions à la prochaine réindexation (SUS-F6) | M |
| P3 | Page : respecter `Retry-After` (bouton désactivé pendant une pause) (reliquat de SUS-F9) | S |

## Notes et hypothèses
- La session SSO `rag-dev` a expiré en cours d'audit : la ventilation des coûts par service (Cost Explorer), qui aurait servi d'indicateur de calcul pour les évaluations et la red team, n'a pas pu être lue. Le coût définitif du 2026-12-01 est de 8,88 $ (reconstruction, red team, évaluations), et 0,47 $ le 2026-12-02 (`contexte/aws/couts-decembre.json`, qui fait foi ; les 2,20 $ d'abord cités étaient un relevé provisoire de 18:00). Chiffres non utilisés pour noter.
- Le filtre `ApplyGuardrail` est appelé à chaque question en mode **détection** (`src/rag_bff/handler.py:142`), donc sans effet sur le traitement : c'est une inférence de mesure. Choix volontaire et documenté (ADR-0096, contexte « à ne pas compter comme un oubli »), non retenu comme constat ; à retirer ou à passer en blocage une fois les faux positifs mesurés.
- Le niveau STANDARD du filtre passe par un profil inter-régions (`infra/modules/prompt-guardrail/main.tf:7,18-19,46-49`) : l'inférence du filtre peut quitter Paris. Effet sur la durabilité non mesurable ici ; non retenu.
- L'utilisation réelle des microVM (nombre de sessions, écart entre questions) n'a pas été observée ; la part de 80 % vient de la mesure du projet (ADR-0093).
- La règle ECR « 10 images au plus » pourrait expirer l'image servie par la prod après 10 constructions : sujet de fiabilité, renvoyé au pilier 03, sans effet sur la durabilité.
- Recoupements à dédupliquer à la synthèse : SUS-F1 avec le pilier 04 (cache) ; SUS-F7 avec le pilier 05 (coût des sessions) ; SUS-F11 avec les piliers 02 et 01 (conservation des traces, inventaire) ; SUS-F4 avec le pilier 05.
