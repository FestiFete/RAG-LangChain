# ADR-0036 — Code de production dans un paquet `src/rag_app`, à côté du laboratoire

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P1) |

## Contexte

Le code existant est une suite de scripts pédagogiques à la racine (tags `v1` à `v4`), référencés par les 21 sections du journal. La production a besoin d'un code configurable (variables d'environnement), testable unitairement et empaquetable dans une image Lambda.

## Décision

Créer un **paquet installable `src/rag_app/`** (backend `uv_build`), à côté des scripts, qui restent le **laboratoire** :

| Module | Responsabilité |
|---|---|
| `config` | Réglages `pydantic-settings`, préfixe `RAG_` (aucun modèle, région ou ressource codés en dur) |
| `providers` | Fabrique du LLM et des embeddings : Ollama ou Bedrock (ADR-0034), imports différés |
| `chunking` | Découpage structurel, séparé en extraction (PDF) / recollage / structure (logique pure, testable) |
| `store` | Interface `ArticleStore` (`search`, `get_article`) ; implémentation Chroma (S3 Vectors en P2) |
| `agent` | Agent à outils construit à partir de dépendances injectées ; limites (`validate_question`, `recursion_limit`) |
| `ingest` | (Ré)indexation de la base configurée, sans jamais supprimer d'autre collection |

Tests unitaires `pytest` (`tests/`) avec doublures (base et LLM factices) : aucun réseau, aucun modèle, aucun PDF.

## Options écartées

| Option | Raison |
|---|---|
| Déplacer et refactoriser tous les scripts dans le paquet | Casse les liens et commandes du journal ; mélange exploration et production |
| Importer les scripts depuis le paquet | Couplage à du code pédagogique non configurable (constantes, variables globales) |

## Conséquences

- + Code de production testable (19 tests en < 1 s), configurable, empaquetable seul dans l'image Lambda
- + Équivalence vérifiée : `evaluate.py app` reproduit la meilleure configuration du laboratoire (recherche 100 %, mots-clés 92 %, citations 11/11)
- - Duplication assumée entre le laboratoire et le paquet ; le laboratoire n'évolue plus (référence historique)

## Références

- APPRENTISSAGE.md §22 ; [architecture/08-application-rag-app.md](../architecture/08-application-rag-app.md)
