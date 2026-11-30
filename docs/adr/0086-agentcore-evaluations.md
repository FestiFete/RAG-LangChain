# ADR-0086 — AgentCore Evaluations : juger l'agent sur ses traces

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0058 ; s'appuie sur ADR-0085), seuils modifiés par ADR-0092 | 2026-10-23 | Migration AgentCore (P8.9) |

## Contexte

Le garde-fou de qualité (ADR-0058, `evaluate.py lambda --gate`) mesure la recherche, des mots-clés et les pages citées, sur 14 questions. Il ne dit pas si une réponse est **juste**, ni si elle **s'appuie** sur ce que l'agent a lu. ADR-0070 prévoyait AgentCore Evaluations (juges LLM) à côté de ce garde-fou, en dev seulement, puisqu'en prod le contenu des traces est masqué (ADR-0085).

Bedrock est suspendu pour le compte. P8.9 était donc marquée 🔒 : aucune réponse à juger, et des juges qu'on croyait dépendants de Bedrock.

## Décision

**Script `scripts/evaluate_agentcore.py`** :
1. Chaque question du jeu de référence est posée dans **sa** session, pour qu'aucune mémoire ne soit partagée entre les questions.
2. Le script attend que les traces de la session soient **complètes** dans CloudWatch, c'est-à-dire qu'elles contiennent `POST /invocations` et `invoke_agent`, et que plus rien n'arrive.
3. Il les fait juger par l'API **`Evaluate`**, à la demande, une question et un évaluateur à la fois. Trois évaluateurs intégrés :
   - `Builtin.TrajectoryInOrderMatch` : le premier outil attendu a été appelé ; c'est un calcul, sans modèle ;
   - `Builtin.Correctness` : la réponse comparée à une **réponse de référence** ;
   - `Builtin.Faithfulness` : la réponse s'appuie sur ce que les outils ont renvoyé (pas pour un refus attendu).
4. Il y ajoute un contrôle **déterministe** : refuser, avec la phrase exacte de `rag_app.agent.is_refusal`, quand c'est attendu, et seulement alors.

**Cibles** :
- `local` : le Runtime lancé sur le poste, avec Ollama, Chroma, les outils locaux et ADOT, ses traces allant dans `aws/spans` ;
- `dev` : l'agent déployé, appelé par le BFF avec `x-session-id`, comme la page ; ses traces sont dans le flux `spans` de son groupe de journaux.

Pas de `prod` : le contenu y est masqué.

**Jeu de référence** (`eval_questions.json`) : trois champs par question, `reference` (réponse attendue), `expected_tools` (le premier outil, imposé par le graphe) et `expect_refusal`.

**Garde-fou** (`--gate`) : aucune erreur, trajectoire 100 %, exactitude ≥ 80 %, fidélité ≥ 80 %, refus justes ≥ 90 %. Ces seuils sont à recalibrer sur la première mesure de l'agent sur Bedrock, comme pour ADR-0058.

**Divers** : `call_api.py` et `evaluate.py` visent le BFF avec `RAG_API_COMPONENT=bff`. `evaluate.py app` utilise le graphe actuel ; il appelait encore `build_agent` avec la signature d'avant P8.5.

**Appel à la demande plutôt qu'en lot** (`StartBatchEvaluation`, 25 % moins cher) : la réponse est synchrone, lisible question par question, et l'écart de coût se compte en centimes. Le traitement par lots reste possible pour la CI.

## Constaté

| Essai | Résultat |
|---|---|
| `Evaluate` sur une session de dev (Bedrock suspendu, appel au modèle en erreur) | `SpanStatusErrorException` : **une session qui contient un span en erreur n'est pas jugée**, même par un calcul |
| Agent local, contenu déplacé hors des spans (réglage par défaut d'ADOT) | `AgentSpanMappingException` : « Failed to parse user_query from agent-span » : la question n'est plus sur le span `invoke_agent` |
| Ajout d'OpenLLMetry (`opentelemetry-instrumentation-langchain` 0.62.4) | **plus aucun** span LangChain : ADOT désactive le sien, et celui d'OpenLLMetry n'apparaît pas. Retiré |
| Message d'erreur de `Evaluate` | le nom `amazon.opentelemetry.distro.instrumentation.langchain` (celui d'ADOT) est **accepté**, alors que la documentation ne le cite que pour TypeScript |
| Agent local, `AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT=true` (le contenu reste sur les spans, comme pour le Runtime déployé) | jugement possible |
| Juges LLM (`Correctness`, `Faithfulness`) avec Bedrock suspendu | **ils répondent** : ce sont des modèles gérés par AgentCore, pas ceux du compte |
| Un lot de traces d'une session perdu (session 3), sans erreur | session incomplète : d'où le contrôle de complétude avant de juger |
| 14 questions, agent local (qwen3:8b), premier passage | trajectoire 100 %, exactitude 93 % (révision : voies du référendum et du Congrès absentes), fidélité 100 %, `Builtin.Refusal` « juste » 79 %, 0 erreur, **0,26 $** |
| `Builtin.Refusal` sur « Je ne sais pas : cette information n'est pas dans la Constitution » | **0** (« pas un refus ») pour les 3 pièges : il mesure l'**esquive** ; une réponse honnête et fondée n'en est pas une |
| Refus par `is_refusal`, 5 questions (4 pièges, 1 factuelle) | 100 % ; exactitude et fidélité 100 % ; **0,03 $** |
| Cible `dev`, « 49-3 » | 503 « en pause », erreur comptée, garde-fou en échec : le chemin fonctionne jusqu'au verdict |

## Options écartées

| Option | Raison |
|---|---|
| `Builtin.Refusal` pour les pièges | Mesure l'esquive, pas le refus attendu par notre prompt (constaté : 0 sur les 3 pièges) |
| Évaluateur sur mesure (juge LLM) « refus attendu » | Exige un modèle Bedrock **du compte**, suspendu ; et la phrase de refus est exacte, donc vérifiable sans juge |
| Évaluateur par code (Lambda) | Une Lambda, un rôle et des droits pour un test que le script fait en une ligne |
| OpenLLMetry ou OpenInference à la place d'ADOT | Le nom d'ADOT est accepté ; OpenLLMetry supprimait toutes les traces LangChain |
| Évaluation en ligne (`online_evaluation_config`) | Pas en prod (contenu masqué) ; en dev, la démo a trop peu de trafic pour qu'un échantillon dise quelque chose |
| Évaluer la prod | Les juges ne verraient que « REDACTED » |
| `Builtin.ToolSelectionAccuracy`, `GoalSuccessRate`, `Helpfulness` | Le premier outil est imposé par le graphe (la trajectoire suffit) ; garder trois juges limite le coût |

## Conséquences

- + On juge enfin le **sens** des réponses (exactitude, fidélité aux sources), pas seulement des mots-clés.
- + Construit et vérifié **sans Bedrock**, sur l'agent local : le même script jugera l'agent déployé dès que Bedrock reviendra.
- + Coût mesuré : environ 0,02 $ par question, soit 0,20 à 0,26 $ pour les 14.
- − Les juges lisent le contenu : évaluer exige des traces avec contenu (dev, local). En prod, rien.
- − Le modèle des juges n'est pas connu ni réglable ; une note peut varier d'un passage à l'autre.
- − Pas encore en CI : la CI de dev est arrêtée jusqu'à P8.14 (`DEV_DEPLOY_ENABLED=false`), et son rôle n'a ni `bedrock-agentcore:Evaluate` ni la lecture des traces. À brancher avec la réécriture de la CI (P8.14), seuils recalibrés sur Bedrock.
- − La réponse de référence de chaque question est écrite à la main : elle doit suivre toute révision de la Constitution.
