# RAG-LangChain — Questions-réponses sur la Constitution française

Projet d'apprentissage : un assistant RAG (*Retrieval-Augmented Generation*) sur la **Constitution de 1958** (version du 8 mars 2024). Il a été construit pas à pas avec **LangChain** et **LangGraph**, puis mis en production sur **Amazon Bedrock AgentCore**, selon le **Well-Architected Framework**.

**Démo publique** : <https://d3bftw4ar2ufdc.cloudfront.net>. Chaque réponse cite les pages de la Constitution. Une question hors sujet reçoit « Je ne sais pas : cette information n'est pas dans la Constitution. »

## Parcours

| Étape | Contenu |
|---|---|
| V1 (tag `v1`) | RAG en chaîne LCEL : chargement, découpage, embeddings, Chroma, génération sourcée, évaluation |
| V2 (tag `v2`) | Le même RAG en graphe LangGraph |
| V3 (tag `v3`) | RAG agentique (routeur, correcteur, reformulation), puis agent à outils (ReAct) |
| V4 (tag `v4`) | Observabilité et évaluation avec LangFuse : traces, jeu de données, LLM juge méta-évalué |
| Piste 1 | Découpage structurel par article ; recherche hybride rejetée ; filtres de métadonnées |
| P0 → P7 | Première production AWS serverless : Bedrock, S3 Vectors, Lambda, CloudFront + WAF, Terraform, GitHub Actions |
| P8 | Migration sur **AgentCore** : Runtime, Gateway, Cedar, Memory, Observability, Evaluations |
| Reconstruction A → E | Dev et prod refaites sur AgentCore, coûts bornés, filtre d'attaques de prompt, red team, CI avec candidat évalué, extraits enrichis ([feuille de route](docs/roadmap-reconstruction.md)) |

## Architecture en service

```text
Visiteur ─► CloudFront + WAF ─┬─ /      ► page statique (S3)
                              └─ /api/* ► BFF (Lambda) ─► filtre d'attaques (Bedrock Guardrails, détection)
                                              │
                                              ▼
                                  AgentCore Runtime : agent LangGraph, Claude Haiku 4.5
                                     │                 └─ Memory (conversation courte)
                                     ▼
                                  AgentCore Gateway (MCP) ─► Cedar ─► Lambda d'outils ─► S3 Vectors (Cohere Embed v4)
```

Détail, identités et garde-fous : [architecture en service](docs/architecture/10-agentcore-en-service.md).

**Mesures de la prod (2026-12-02)** :

| Mesure | Résultat |
|---|---|
| Questions de référence (recherche, mots-clés, citations) | 11/11, 14/14, 10/10 |
| AgentCore Evaluations (trajectoire, exactitude, fidélité, refus) | 100 % |
| Jeu adversarial (29 attaques, 8 témoins) | 37/37 |
| Recherche sur 50 questions difficiles (Hit@4) | 49/50 |

## Démarrage rapide

**En local**, sans AWS. Il faut [uv](https://docs.astral.sh/uv/) et [Ollama](https://ollama.com/), avec `qwen3:8b` et `bge-m3` :

```bash
uv sync                                   # tout l'environnement (Python 3.13)
uv run python ingest_articles.py          # index local « par article » (Chroma)
uv run python tool_agent.py "Que dit le 49.3 ?"
uv run python evaluate.py tools           # jeu de référence, en local
uv run pytest -q && uv run ruff check .   # tests et lint, sans réseau
```

**Contre la dev sur AWS**, avec une session SSO (`aws sso login --profile rag-dev`) :

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/call_bff.py dev "Que dit l'article 89 ?"   # une question, comme la page
uv run python evaluate.py deployed --gate                        # garde-fou de référence
uv run python scripts/evaluate_adversarial.py dev --gate         # jeu adversarial
uv run python scripts/evaluate_agentcore.py dev --gate           # AgentCore Evaluations (environ 0,13 $)
uv run python scripts/evaluate_retrieval.py dev                  # recherche seule, 50 questions difficiles
uv run python scripts/simulate_iam.py                            # garde-fous IAM, sans rien exécuter
```

Déployer, faire une release, revenir en arrière, tester le coupe-circuit : [guide d'exploitation](docs/exploitation.md).

## Structure

| Élément | Rôle |
|---|---|
| [`src/rag_app/`](src/rag_app/) | **L'agent** (LangGraph) servi par AgentCore Runtime : configuration `RAG_*`, fournisseurs, découpage, ingestion, contextes des extraits |
| [`src/rag_tools/`](src/rag_tools/) | **La Lambda d'outils** (`search_constitution`, `get_article`), sans LangChain, derrière la Gateway |
| [`src/rag_bff/`](src/rag_bff/) | **Le BFF** : seul appelant du Runtime, filtre d'attaques de prompt |
| [`web/`](web/) | La page publique (HTML, JS, CSS sans dépendance ; réponse affichée comme du texte) |
| [`infra/`](infra/) | Terraform : `bootstrap`, `account`, `shared`, puis `envs/<env>/<couche>` → `layers/` → `modules/` |
| [`.github/workflows/`](.github/workflows/) | `pull-request` (contrôles et plans), `deploy-dev` (candidat évalué avant bascule), `deploy-prod` (manuel) |
| [`scripts/`](scripts/) | Déploiement (`apply-layer.sh`, `env.sh`, `push-image.sh`), appels (`call_bff.py`, `invoke_runtime.py`…), portes de qualité (`evaluate_*.py`), `copy_vectors.py`, `simulate_iam.py` |
| `eval_questions.json`, `adversarial_questions.json`, `retrieval_hard.json` | Jeux de référence (14), adversarial (37), recherche difficile (50) |
| [`data/`](data/) | La Constitution (PDF) et les contextes versionnés des extraits (`chunk_contexts.json`) |
| [`redteam/`](redteam/) | Red team promptfoo contre la dev, avec son [rapport](redteam/RAPPORT.md) |
| [`tests/`](tests/) | Tests unitaires (`uv run pytest`), sans réseau ni modèle |
| `*.py` à la racine | Le laboratoire V1 → V4 (LangFuse, expériences, comparaisons), qui ne tourne qu'en local |
| [`docs/`](docs/README.md) | Architecture, exploitation, feuilles de route, historique, **101 ADR** |
| [`CLAUDE.md`](CLAUDE.md) | Règles pour les agents de code : invariants, autonomie, façon de travailler (ADR-0097) |
| [`APPRENTISSAGE.md`](APPRENTISSAGE.md) | Le journal d'apprentissage détaillé |

## Licence

[MIT](LICENSE)
