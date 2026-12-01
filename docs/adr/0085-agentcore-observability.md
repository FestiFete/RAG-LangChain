# ADR-0085 — AgentCore Observability : traces ADOT, Transaction Search, contenu masqué en prod

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0080, ADR-0082, ADR-0083 ; ADR-0061 pour la couche account) | 2026-10-23 | Migration AgentCore (P8.8) |

## Contexte

Depuis la bascule (ADR-0083), l'agent tourne dans AgentCore Runtime, sans LangFuse (ADR-0070). On ne voyait plus que des journaux et les métriques fournies par AgentCore : ni l'enchaînement des étapes (graphe, outils, modèle), ni le chemin d'une question. Trois constats de départ :

- AgentCore Observability **exige CloudWatch Transaction Search**, un réglage du **compte** par région. Il n'était pas actif (`get-trace-segment-destination` : `XRay`).
- La couche `account` (budget et coupe-circuit, ADR-0054, ADR-0061) avait été détruite avec le reste, et ne pouvait plus s'appliquer : elle exigeait le contrat `api/role-name` de dev **et** de prod, absents pendant la migration.
- AgentCore crée lui-même les groupes de journaux du Runtime (`/aws/bedrock-agentcore/runtimes/<identifiant>-<endpoint>`), **sans limite de durée** (dette d'ADR-0080).

Décisions du 2026-10-23 : Transaction Search géré par Terraform dans la couche `account` ; contenu des conversations visible en dev, masqué en prod ; CVE d'OpenTelemetry acceptée (voir plus bas).

## Décision

**Couche `account`** (appliquée par l'administrateur) :
- **Transaction Search** : politique de ressource de CloudWatch Logs (X-Ray, et lui seul, pour ce compte, écrit dans `aws/spans`), destination `CloudWatchLogs`, **1 %** des traces indexées (gratuit). Retirer ces ressources ne désactive rien : `everything.sh down` remet la destination à `XRay`.
- **Coupe-circuit** : il protège les rôles qui appellent Bedrock et dont le contrat **existe** (`api`, `agent`, `tools` ; aujourd'hui `rag-dev-runtime` et `rag-dev-tools`). Un bloc `check` avertit si un environnement n'a aucun rôle protégé (prod, aujourd'hui). Le budget a été recréé (0,93 $ dépensés sur 20 $).

**Image du Runtime** : `aws-opentelemetry-distro` 0.21 (ADOT) dans le groupe `runtime`, lancé par `opentelemetry-instrument python -m rag_app.runtime`. ADOT décrit le graphe (`invoke_agent LangGraph`), chaque outil (`execute_tool`), chaque appel au modèle (`chat`), et les appels AWS (Memory, Gateway). Au démarrage, le journal `tracing_configured` liste les **noms** des variables de traçage (jamais leurs valeurs).

**Couche `agent`** (variables d'environnement) :
- `OTEL_METRICS_EXPORTER=none` : les métriques EMF d'ADOT coûtent 0,30 $ chacune par mois ; celles d'AgentCore (`AWS/Bedrock-AgentCore`) sont gratuites.
- `OTEL_PYTHON_LOGGING_AUTO_INSTRUMENTATION_ENABLED=false` : nos journaux JSON sortent déjà sur la sortie standard ; une copie OTLP doublerait les métriques des filtres.
- `trace_content` (dev : `true`, défaut : `false`). À `false` : `AWS_REDACT_SPAN_ATTRIBUTES` (6 attributs `gen_ai.*` : messages, instructions, arguments, résultats et description des outils) remplace le contenu par `REDACTED` **dans le conteneur, avant tout envoi** ; plus `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=false` et `AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT=true`.

**Rôle du Runtime** (et limite `github-rag-ci-workload-boundary`) : `xray:PutTraceSegments`, `PutTelemetryRecords`, `GetSamplingRules`, `GetSamplingTargets` ; **`logs:PutResourcePolicy` sur ses propres groupes** : à chaque mise à jour, AgentCore pose avec ce rôle la politique qui autorise X-Ray à écrire dans le flux `spans` du groupe de l'agent.

**BFF** : traçage X-Ray **actif** (`tracing_config { mode = "Active" }`) et droits d'écriture des traces. Indispensable : voir « Constaté ».

**Conservation** : les groupes du Runtime sont créés par AgentCore une seconde après le Runtime et l'endpoint (constaté) ; Terraform ne peut ni les créer avant (l'identifiant n'est connu qu'après), ni les adopter. Un `terraform_data` fixe donc la conservation (**14 jours**) par l'API, juste après, en réessayant ; la commande est idempotente. `aws/spans`, préfixe réservé à AWS, est créé par X-Ray avec **30 jours** (constaté).

**Métriques** (couche `observability`) : les refus et les tokens sont lus dans les journaux **du Runtime** (seul l'agent les connaît), les questions, 500 et 503 dans ceux du BFF. Le contrat de la couche `agent` publie `log-group`. La table « Dernières erreurs » lit les deux groupes.

**Dépendances** : LangFuse passe dans un groupe `langfuse`, déclaré **incompatible** avec `runtime` (`[tool.uv] conflicts`) : ADOT 0.21 exige `opentelemetry-api==1.44.0`, LangFuse (même 4.18) au moins 1.45. L'image de l'ancienne Lambda l'installe (`--group langfuse`) ; la CI rejoue `tests/test_tracing.py` dans cet environnement ; `pip-audit` analyse les deux ensembles. Le retrait de LangFuse est reporté à P8.14, avec l'ancienne Lambda.

## Constaté

| Essai | Résultat |
|---|---|
| `apply` `account` | Budget et coupe-circuit recréés ; `aws/spans` refusé (« Log groups starting with AWS/ are reserved ») ; destination `CloudWatchLogs` **ACTIVE** au bout de **6 min 5 s** |
| Image en local, `opentelemetry-instrument`, sans parent de trace | traces dans `aws/spans` en ~20 s : `POST /invocations`, `invoke_agent LangGraph`, `execute_tool get_article`, `chat …` (ERROR : Bedrock suspendu), STS, Gateway |
| Runtime déployé, questions par le BFF | **aucune trace**, aucune erreur dans le conteneur |
| CloudTrail, rôle `rag-dev-runtime` | `logs:PutResourcePolicy` **AccessDenied** à chaque mise à jour du Runtime (13:43, 14:36) |
| Droit accordé, Runtime mis à jour | politique `XRayTransactionSearchAccess` posée sur le groupe `…-live` ; toujours **aucune trace** |
| BFF en traçage **actif** | trace complète : `rag-dev-bff` → `POST /invocations` → `ListEvents` (Memory) → Gateway → `execute_tool get_article` → `chat` (ERROR) ; spans de l'agent dans le flux `spans` de son groupe, ceux de Lambda dans `aws/spans` |
| Dev : contenu | `gen_ai.tool.call.arguments` = `{"number":"89"}`, résultat = texte de l'article, `gen_ai.input.messages` = la question |
| Réglages de prod (local), question avec `marqueur-confidentiel-xyz` | 10 spans, marqueur **absent** ; arguments, résultat et messages = `REDACTED` |
| Variables injectées par AgentCore (journal `tracing_configured`, en plus des défauts d'ADOT) | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `…_LOGS_ENDPOINT`, `…_LOGS_HEADERS`, `…_TIMEOUT`, `OTEL_PYTHON_DISTRO`, `OTEL_PYTHON_CONFIGURATOR`, `OTEL_PYTHON_EXCLUDED_URLS`, `OTEL_RESOURCE_ATTRIBUTES` |
| Conservation des groupes du Runtime | `-DEFAULT` et `-live` : 14 jours |
| Plans `account`, `shared`, `agent`, `bff`, `observability`, `gateway`, `edge`, `tools` | vides |

**La cause du silence** : botocore ajoute à l'appel `InvokeAgentRuntime` l'en-tête `X-Amzn-Trace-Id` de la Lambda. En mode PassThrough, il porte `Sampled=0` ; ADOT suit la décision du parent (`parentbased`) et jette **toutes** les traces, sans erreur. En local, sans parent, tout était échantillonné.

## Risque accepté : CVE-2026-114603

`opentelemetry-api` 1.44.0, imposée **exactement** par ADOT 0.21 (dernière version), est touchée par un déni de service : un en-tête `tracestate` géant (~100 Ko) coûte plusieurs secondes de calcul. Corrigé en 1.45.1. **Non atteignable ici** : seul AgentCore appelle le conteneur, au nom du BFF, qui n'envoie que le corps de la requête, jamais les en-têtes du visiteur. `pip-audit` ignore **cette seule** CVE (commentaire dans `.pre-commit-config.yaml`) ; à retirer dès qu'une version d'ADOT accepte la 1.45.1.

## Options écartées

| Option | Raison |
|---|---|
| Transaction Search en commandes CLI | Hors de l'état Terraform : on ne verrait pas qui l'a activé ni comment le remettre |
| Créer les groupes du Runtime par Terraform | Impossible avant (nom inconnu), conflit après (AgentCore les crée en une seconde) |
| Retirer `logs:CreateLogGroup` au Runtime | AgentCore crée ses groupes avec ce rôle dès la création : on perdrait ses journaux |
| `UNIFIED_TRACES_DESTINATION_ENABLED=false` (tout dans `aws/spans`) | Les traces de l'agent resteraient 30 jours dans un groupe commun ; dans son groupe, elles suivent sa conservation (14 jours) |
| Forcer OpenTelemetry 1.45.1 (`override-dependencies`) | ADOT tournerait sur des versions qu'AWS n'a pas testées |
| Retirer l'en-tête de trace dans le BFF | Le Runtime échantillonnerait seul, mais la trace perdrait son début (CloudFront → BFF) |
| Métriques EMF d'ADOT | 0,30 $ par métrique et par mois, pour des mesures déjà fournies par AgentCore |
| Traiter LangFuse dès maintenant | P8.14 retire l'ancienne Lambda : on retire LangFuse avec elle, une seule fois |

## Conséquences

- + Une question se suit de bout en bout, une trace par question : BFF, Runtime, mémoire, Gateway, outil, modèle, avec la durée de chaque étape.
- + Le contenu ne quitte pas le conteneur en prod ; en dev, il sert à comprendre et à évaluer (P8.9).
- + Le compte retrouve un budget et un coupe-circuit, qui couvrent désormais le Runtime et les outils.
- + Coût estimé : quelques centimes par mois (traces à 0,35 $/Go, indexation de 1 % gratuite).
- − Transaction Search vaut pour **tout le compte** dans eu-west-3 : toute autre application qui envoie des traces à X-Ray est concernée.
- − La conservation des groupes du Runtime passe par l'API (`terraform_data`, `local-exec`) : l'`apply` exige l'AWS CLI et des identifiants dans l'environnement.
- − `logs:PutResourcePolicy` sur ses propres groupes : le rôle pourrait ouvrir ses journaux à un autre service ; limité aux groupes de **ce** Runtime.
- − Un seul environnement Python ne peut plus avoir ADOT et LangFuse : `uv run --no-group runtime --group langfuse` pour les scripts du laboratoire qui l'utilisent.
- − Pas encore de traces de la Gateway (livraison « vended » vers X-Ray, à activer) ni de la Lambda d'outils (traçage actif) : la trace montre l'appel HTTP vers la Gateway, pas l'intérieur.
- − Les métriques de refus et de tokens n'ont pas encore été observées : il faut une réponse 200, donc Bedrock.
