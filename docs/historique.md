# Historique des étapes réalisées

Chaque étape a fait l'objet d'un commit. Le détail pédagogique (concepts, code, observations, pièges, exercices) est dans [`APPRENTISSAGE.md`](../APPRENTISSAGE.md) ; les décisions dans les [ADR](adr/README.md) ; les schémas dans [`architecture/`](architecture/README.md).

## Cadrage (14 octobre 2026)

Décisions initiales : corpus (ADR-0001), exécution locale (ADR-0002), Python 3.13 + uv (ADR-0003), Chroma (ADR-0004), méthode « une brique, une exécution, une observation, un commit ».

## V1 — RAG en chaîne LCEL · tag `v1`

| Commit | Étape | Fichiers | Résultat clé |
|---|---|---|---|
| `5beca59` | Environnement et chargement du PDF | `loader.py`, `01_load.py` | 40 `Document` ; loader maison (ADR-0005) ; PDF 2015 remplacé par 2024 |
| `1b68a98` | Découpage | `02_split.py` | 117 chunks (ADR-0006) ; rôle du chevauchement |
| `68e59ac` | Embeddings | `03_embeddings.py` | Le sens l'emporte sur les mots ; aveugles à la négation et aux chiffres |
| `80ae65c` | Indexation et recherche | `config.py`, `ingest.py`, `04_search.py` | Bonne page en #1 pour 3/3 questions ; la recherche ne dit jamais « rien trouvé » |
| `e9cb7a9` | Génération | `query.py` | Chaîne LCEL (ADR-0007) ; refus hors corpus ; échecs de génération analysés |
| `8380c01` | Évaluation | `eval_questions.json`, `evaluate.py` | Hit@1 91 %, mots-clés 85 %, citations 9/9 avec k = 1 (ADR-0008, ADR-0009) |

## V2 — LangGraph · tag `v2`

| Commit | Étape | Fichiers | Résultat clé |
|---|---|---|---|
| `d69afda` | Graphe `retrieve → generate → add_sources` | `graph_rag.py` | État, nœuds, arêtes ; nœud non relié ignoré sans erreur ; clé écrasée (ADR-0010) |

## V3 — RAG agentique · tag `v3`

| Commit | Étape | Fichiers | Résultat clé |
|---|---|---|---|
| `56e650c` | Correcteur et graphe correctif | `grader.py`, `agentic_rag.py` | Sortie structurée ; boucle de reformulation ; la reformulation hallucine (ADR-0011, ADR-0012) |
| `7e6137a` | Routeur hybride | `agentic_rag.py` | Regex + LLM booléen ; 49.3 retrouvé ; hors sujet refusé en 0 s (ADR-0013) |
| `b691dd7` | Évaluation de la V3 | `evaluate.py`, `grader.py` | Égalité avec la V1, 3× plus lent ; correcteur « au moins une phrase » |
| `ffc94ac` | Agent à outils | `tool_agent.py` | ReAct ; décomposition des questions ; citations inventées sans recherche |
| `fdbd577` | Premier appel imposé | `tool_agent.py` | `tool_choice` ignoré par Ollama → `force_search` ; recherche 100 % (ADR-0014) |

## V4 — Observabilité et évaluation · tag `v4`

| Commit | Étape | Fichiers | Résultat clé |
|---|---|---|---|
| `3b7561b` | Traçage LangFuse | `observability.py`, `trace_demo.py` | Traces ; échec de fidélité localisé (ADR-0015) |
| `4c6dc77` | Dataset et expériences | `upload_dataset.py`, `experiment.py` | Les trois versions à égalité sur les mots-clés |
| `bb548b1` | LLM juge de fidélité | `judge.py`, `judge_cases.json`, `experiment_report.py` | La fausse prémisse acceptée par l'agent est enfin détectée (ADR-0016) |
| `88f5dbc` | Mise au point du juge, bilan | `judge.py`, `judge_cases.json` | Méta-évaluation 12/15 ; refus déterministes (ADR-0017) |

## Pour aller plus loin — Piste 1

| Commit | Étape | Fichiers | Résultat clé |
|---|---|---|---|
| `77dae48` | Découpage structurel | `article_loader.py`, `ingest_articles.py`, `compare_chunking.py` | 146 chunks, alinéas numérotés ; recherche inchangée (ADR-0018) |
| `0dca5ef` | Recherche hybride | `hybrid_search.py` | Résultat négatif : Hit@1 10/11 → 7/11 (ADR-0019) |
| `bffd933` | Filtre de métadonnée | `agentic_rag.py`, `tool_agent.py` | Agent : fidélité 0.769 → **1.000** (ADR-0020) |

## Scores de référence (avant la production)

| Version | Découpage | Recherche | Mots-clés | Citations | Fidélité |
|---|---|---|---|---|---|
| V1 (k = 1) | 1000 caractères | 0.909 | 0.846 | 1.000 | 0.923 |
| V1 (k = 1) | par article | 0.909 | 0.846 | 0.900 | 0.923 |
| V3 graphe | par article | 0.909 | 0.846 | 1.000 | 0.923 |
| **Agent à outils** | **par article** | **1.000** | **0.923** | **1.000** | **1.000** |

## Production (à partir du 19 octobre 2026)

Cadrage en 11 questions → ADR-0021 à ADR-0034, architecture cible [07-production-aws](architecture/07-production-aws.md), plan dans la [feuille de route](roadmap-production.md).

## Migration sur AgentCore (P8, octobre–novembre 2026)

Le cadrage (ADR-0070) remplace la Lambda d'agent par Amazon Bedrock AgentCore, en briques P8.0 à P8.14 ([feuille de route](roadmap-agentcore.md)) :
- la Lambda d'outils derrière la **Gateway** ;
- les politiques **Cedar** ;
- l'agent sur le **Runtime**, derrière un **BFF** ;
- **Memory** courte ;
- **Observability** et **Evaluations**.

La sécurité est prouvée par le simulateur IAM (ADR-0072 à ADR-0090).

## Reconstruction (à partir du 30 novembre 2026)

Bedrock de nouveau disponible : la dev puis la prod sont reconstruites sur AgentCore, en phases A → E ([feuille de route](roadmap-reconstruction.md)).

| Date | Étape | PR | Résultat |
|---|---|---|---|
| 2026-11-30 | A, B : dev complète sur AgentCore | #57–#61 | page, BFF, Runtime, Gateway, Cedar, Memory, outils |
| 2026-11-30 | C1 : coûts bornés | #71–#75 | coupe-circuit étendu au BFF, profils d'application étiquetés, alarmes AgentCore |
| 2026-12-01 | C2, C2b, C2c : injection de prompt | #76, #78, #81 | filtre STANDARD en détection (14/25 attaques) ; jeu adversarial 37/37 ; red team 73/84 → 79/84 → écart d'appréciation corrigé |
| 2026-12-01 | C3, C4 : CI et prod | #79, #80 | candidat évalué avant la bascule (dev) ; `deploy-prod` avec retour arrière |
| 2026-12-01 | D1 : **prod en ligne** | #83–#86 | référence 11/11, 14/14, 10/10 ; adversarial 37/37 ; AgentCore Evaluations 100 % |
| 2026-12-01 | C1d : coupe-circuit testé de bout en bout | #89 | 503 « en pause » prouvé ; prod coupée 5 min par erreur, d'où la procédure (ADR-0100) |
| 2026-12-02 | E2 : banc de la recherche | #91, #92 | 50 questions difficiles : Hit@4 46 → **49**, Hit@1 35 → **45**, MRR 0,81 → **0,94** (extraits enrichis) |

## Scores en service (prod, 2026-12-02)

| Mesure | Score |
|---|---|
| Questions de référence (recherche, mots-clés, citations) | 11/11, 14/14, 10/10 |
| AgentCore Evaluations (trajectoire, exactitude, fidélité, refus) | 100 % |
| Jeu adversarial (29 attaques, 8 témoins) | 37/37 |
| Recherche, 50 questions difficiles (Hit@1, Hit@4, MRR@4) | 45/50, 49/50, 0,94 |
