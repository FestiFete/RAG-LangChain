# ADR-0079 — Le contrat HTTP du Runtime : le SDK bedrock-agentcore, un cœur commun avec la Lambda

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0064, ADR-0078) ; vrai code HTTP remplacé par une enveloppe : ADR-0081 | 2026-10-23 | Migration AgentCore (P8.5b) |

## Contexte

AgentCore Runtime exécute un conteneur **ARM64** qui sert, sur le port **8080**, `GET /ping` (l'état : `Healthy` ou `HealthyBusy`) et `POST /invocations` (le travail). Il transmet l'identifiant de requête et de session dans les en-têtes `X-Amzn-Bedrock-AgentCore-Runtime-Request-Id` et `-Session-Id`. Notre agent, lui, est enveloppé par un gestionnaire Lambda (Function URL) qui valide, appelle l'agent et classe les erreurs (400, 503 + Retry-After, 500 : ADR-0064).

## Décision

- **Le SDK `bedrock-agentcore`** (`BedrockAgentCoreApp`, `@app.entrypoint`) sert le contrat : `/ping` répondu par le SDK, même pendant un calcul (un gestionnaire synchrone tourne dans un pool de threads), identifiants de requête et de session rangés dans `BedrockAgentCoreContext`.
- **Un cœur commun** : `rag_app.handler.answer(question, request_id) → (code, corps, en-têtes)`. La Lambda (`handler`) et le Runtime (`rag_app.runtime.invoke`) ne font que traduire leur enveloppe. Le point d'entrée du Runtime renvoie une `JSONResponse` avec le **vrai code HTTP** : le BFF (P8.6) n'aura qu'à le relayer.
- **Un groupe de dépendances `runtime`** (`pyproject.toml`) : le SDK et ses dépendances (Starlette, WebSockets) n'entrent que dans l'image du Runtime ; l'image de la Lambda (`--no-default-groups`) ne change pas.
- **`Dockerfile.runtime`** : `python:3.13-slim` figée par empreinte, environnement virtuel construit avec `uv` (`--no-default-groups --group runtime`), code compilé, utilisateur **non root** (uid 10001), `CMD python -m rag_app.runtime`. Pas d'Ollama dans l'image : le Runtime utilise Bedrock.
- **Journaux** : nos lignes JSON (`configure_local_logging`) et celles du SDK (avec `requestId`), sans propagation du SDK vers notre gestionnaire (sinon chaque ligne sort deux fois, constaté).

## Constaté

| Essai | Résultat |
|---|---|
| Processus local (`uv run --group runtime python -m rag_app.runtime`), Ollama + Gateway, en-tête `Request-Id: essai-1` | ✅ réponse sur l'article 89 en 11 s ; `request_id: "essai-1"` dans la réponse et les journaux |
| Image : `docker buildx build --platform linux/arm64` | 23 s, 475 Mo, `arm64` ; `/ping` → `Healthy` ; processus en uid 10001 |
| Conteneur, modèle Bedrock (suspendu), Gateway par le rôle testeur | prêt en **1 s** ; **503**, `Retry-After: 3600`, `reason: "paused"`, `errorCode: ValidationException` |
| Sans en-tête `Request-Id` | le SDK génère un UUID |
| `/ping` interrogé toutes les 0,5 s **pendant** une invocation (Ollama, ~10 s) | toujours `Healthy` : le SDK ne passe en `HealthyBusy` que pour les tâches de fond déclarées (`add_async_task`, `@app.async_task`) |

## Options écartées

| Option | Raison |
|---|---|
| Serveur maison (Starlette ou bibliothèque standard) | Le SDK gère déjà `/ping`, `HealthyBusy`, les en-têtes de session ; à suivre seuls quand le contrat évolue |
| Le SDK dans les dépendances principales | L'image de la Lambda grossirait de dépendances qu'elle n'utilise pas |
| Toujours répondre 200 avec `{"status": …}` dans le corps | Le BFF devrait réinterpréter le corps ; le code HTTP dit déjà tout |
| Image de base `public.ecr.aws/lambda/python` | Elle embarque le client d'exécution Lambda ; le Runtime n'a besoin que de Python |

## Conséquences

- + Le même agent, la même validation, les mêmes erreurs dans la Lambda et dans le Runtime : la bascule (P8.6) ne change pas le comportement visible.
- + Démarrage en 1 s : le démarrage à froid du Runtime sera dominé par le tirage de l'image, pas par Python.
- + Testable sans AWS (`TestClient` de Starlette, agent factice) et en local avec Ollama.
- − Une seconde image à construire et à suivre (empreintes, Dependabot), à pousser dans un dépôt ECR (P8.5c).
- + `HealthyBusy` sert au travail qui **survit** à la réponse (le Runtime ne voit que les requêtes en cours) : il empêche l'arrêt de la session pour inactivité. L'agent répond d'un bloc, sans tâche de fond : rien à déclarer (à revoir si la mémoire, P8.7, écrit en arrière-plan).
- − Le SDK utilise `datetime.utcnow()`, obsolète en Python 3.13 (avertissement dans les tests, sans effet).
