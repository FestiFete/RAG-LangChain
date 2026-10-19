# RAG-LangChain — Questions-réponses sur la Constitution française

Projet d'apprentissage : un assistant RAG (*Retrieval-Augmented Generation*) sur la **Constitution de 1958** (version du 8 mars 2024), construit pas à pas avec **LangChain**, **LangGraph** et **LangFuse**, puis préparé pour une mise en production sur **AWS** selon le **Well-Architected Framework**.

## Parcours

| Version | Tag | Contenu |
|---|---|---|
| V1 | `v1` | RAG en chaîne LCEL : chargement, découpage, embeddings, Chroma, génération sourcée, évaluation |
| V2 | `v2` | Le même RAG en graphe LangGraph |
| V3 | `v3` | RAG agentique : routeur, correcteur de pertinence, reformulation ; puis agent à outils (ReAct) |
| V4 | `v4` | Observabilité et évaluation avec LangFuse : traces, dataset, expériences, LLM juge méta-évalué |
| Piste 1 | — | Découpage structurel par article, recherche hybride (rejetée), filtres de métadonnées |
| Production | — | Cible AWS serverless (Bedrock, S3 Vectors, Lambda, CloudFront + WAF, Terraform, GitHub Actions) — **en cours** |

Meilleure configuration mesurée : l'**agent à outils sur le découpage par article** (recherche 100 %, mots-clés 92 %, citations 100 %, fidélité 100 % sur le jeu de référence).

## Démarrage rapide (local)

Prérequis : [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com/) avec `qwen3:8b` et `bge-m3`.

```bash
uv sync                                   # dépendances (Python 3.13)
uv run python ingest.py                   # index « 1000 caractères »
uv run python ingest_articles.py          # index « par article »
uv run python tool_agent.py "Que dit le 49.3 ?"
uv run python evaluate.py tools           # évaluation sur le jeu de référence
```

Traçage et expériences LangFuse : copier `.env.example` en `.env` et y renseigner les clés.

## Structure

| Élément | Rôle |
|---|---|
| `loader.py`, `article_loader.py` | Chargement du PDF (par page / par article) |
| `ingest.py`, `ingest_articles.py` | Indexation dans Chroma |
| `query.py` | V1 : chaîne LCEL |
| `graph_rag.py` | V2 : graphe LangGraph |
| `grader.py`, `agentic_rag.py` | V3 : correcteur, routeur, graphe correctif |
| `tool_agent.py` | V3 bis : agent à outils |
| `evaluate.py`, `eval_questions.json` | Évaluation (locale, ou de la Lambda déployée : `evaluate.py lambda`) |
| `call_api.py` | Appel signé (SigV4) de la Function URL déployée |
| `scripts/put_langfuse_keys.py` | Copie des clés LangFuse du `.env` vers SSM SecureString (sans les afficher) |
| `scripts/invalidate-web.sh` | Invalidation du cache CloudFront après un déploiement de `web/` |
| [`web/`](web/index.html), `serve_web.py` | Page de démonstration (HTML, JS, CSS sans dépendance) et serveur local qui imite CloudFront |
| `observability.py`, `experiment.py`, `judge.py`, `experiment_report.py` | V4 : LangFuse, expériences, LLM juge |
| `01_load.py` … `04_search.py`, `compare_chunking.py`, `hybrid_search.py` | Scripts d'exploration pédagogiques |
| [`src/rag_app/`](src/rag_app/__init__.py) | **Code de production** : configuration `RAG_*`, fournisseurs Ollama/Bedrock, découpage, base d'articles, agent, ingestion |
| [`Dockerfile`](Dockerfile), [`scripts/push-image.sh`](scripts/push-image.sh) | Image ARM64 de la Lambda (dépendances de production seulement) et envoi dans ECR |
| [`infra/`](infra/) | Terraform : `bootstrap` (état), `modules/`, `shared` (ECR), `envs/dev/*` |
| [`tests/`](tests/) | Tests unitaires (`uv run pytest`), sans réseau ni modèle |
| [`docs/`](docs/README.md) | Historique, feuille de route, architecture (Mermaid), ADR |
| [`APPRENTISSAGE.md`](APPRENTISSAGE.md) | Journal d'apprentissage détaillé |

## Licence

[MIT](LICENSE)
