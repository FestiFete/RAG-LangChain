# ADR-0078 — Les outils de l'agent, découverts dans la Gateway (client MCP maison)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0064, ADR-0076) | 2026-10-23 | Migration AgentCore (P8.5a) |

## Contexte

L'agent LangGraph construisait ses deux outils lui-même, sur la base vectorielle (`store`). Sur AgentCore Runtime (P8.5), il doit les **découvrir** dans la Gateway par MCP, avec l'identité du Runtime, sans connaître ni la Lambda ni S3 Vectors. Bedrock étant suspendu, cette brique devait se vérifier sans lui.

## Décision

- **Un client MCP maison**, `rag_app/gateway.py` : JSON-RPC sur HTTPS, signé SigV4 (`bedrock-agentcore`), synchrone, sans dépendance nouvelle. `scripts/call_gateway.py` l'utilise aussi : un seul client.
- **Les outils viennent de `tools/list`** : un `StructuredTool` par outil annoncé, avec la description et le schéma de la Gateway. Le LLM voit le nom court (`get_article`), l'appel part avec le nom complet (`constitution___get_article`). Les passages JSON redeviennent des `Document` : les sources de la réponse sont conservées.
- **`build_agent(llm, tools, settings)`** reçoit ses outils ; `local_tools(store, settings)` garde l'ancien chemin (la Lambda, jusqu'à P8.6). Réglage `RAG_TOOLS_SOURCE` (`local` ou `gateway`), `RAG_GATEWAY_URL`, et en local `RAG_GATEWAY_ROLE_ARN` (le testeur : l'administrateur est refusé, ADR-0075). Le graphe refuse de démarrer sans `get_article` et `search_constitution`.
- **Refus et pannes ne suivent pas le même chemin** :
  - un **refus** (Cedar, HTTP 200 + `-32002`) est rendu au LLM comme résultat d'outil, avec un mode d'emploi (« corrige l'argument, ou utilise un autre outil ») : il peut se corriger ;
  - une **panne** (`isError`, que la Gateway masque en « An internal error occurred », une Gateway en 5xx ou qui expire) lève `ToolUnavailable` et devient un **503 + Retry-After** (ADR-0064) : le LLM n'en saura rien.
- **La description de `number`** (`tool_schemas.json`, donc la Gateway) dit la forme attendue : le numéro seul, `49` pour « le 49-3 », et qu'un numéro à tiret refusé se réessaie sans le tiret.
- Pour le serveur du Runtime (P8.5b), le SDK `bedrock-agentcore` est retenu ; l'adaptateur `langchain-mcp-adapters` est écarté (ci-dessous).

## Constaté

Qwen3 8B en local (Ollama) → outils découverts dans la Gateway → rôle testeur → Cedar → Lambda → S3 Vectors :

| Question | Avant les corrections | Après |
|---|---|---|
| « Que dit l'article 89 ? » | ✅ réponse et source (page 33) | inchangé |
| « Que dit l'article 49-3 ? » | 1 `get_article("49-3")`, refusé par Cedar ; l'agent abandonne : « Je ne sais pas » | `get_article` × 2 : `49-3` refusé, puis `49` ; réponse juste sur l'alinéa 3, source pages 16-17 |
| « Qui vote les lois ? » | 200 « Je ne sais pas : ce n'est pas dans la Constitution » (Bedrock suspendu : panne prise pour une absence) | **503** « momentanément indisponible », `errorCode: ToolError` |

## Options écartées

| Option | Raison |
|---|---|
| `langchain-mcp-adapters` (+ SDK `mcp` 1.x) | Outils asynchrones seulement : tout le graphe en `ainvoke` ; authentification SigV4 à écrire pour httpx ; sources à reconstruire depuis le texte |
| Garder les noms complets (`constitution___get_article`) pour le LLM | Le graphe (premier appel imposé), le prompt et les tests changent pour un préfixe sans intérêt pour le modèle |
| Rendre toute erreur d'outil au LLM (`handle_tool_error`) | Constaté : une panne devient une fausse réponse « ce n'est pas dans la Constitution » |
| Normaliser « 49-3 » en « 49 » dans le routeur du graphe | La politique Cedar resterait invisible à l'agent ; l'agent doit savoir lire un refus |

## Conséquences

- + L'agent ne connaît plus ses outils : ajouter un outil à la cible (et l'autoriser en Cedar) suffit à le lui donner.
- + L'agent complet se teste **sans Bedrock**, en local, contre la vraie Gateway : Ollama pour le modèle, le rôle testeur pour l'identité.
- + Un refus de politique est rattrapable ; une panne fait un 503 honnête.
- − Un aller-retour réseau par appel d'outil, plus `initialize` et `tools/list` au démarrage du graphe (une fois par démarrage à froid).
- − Le journal d'une panne ne liste pas les outils déjà appelés : on ne sait pas, après coup, quel appel a échoué (à reprendre avec l'observabilité, P8.8).
- − Les identifiants du rôle endossé en local expirent après une heure : relancer le processus.
