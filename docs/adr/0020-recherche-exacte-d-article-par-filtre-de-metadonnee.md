# ADR-0020 — Recherche exacte d'article par filtre de métadonnée

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | Piste 1 |

## Contexte

La recherche exacte (V3.3) parcourait tous les chunks avec des regex et des règles d'arrêt (~30 lignes fragiles).

## Décision

`lookup_article` = `articles_store.get(where={article, texte})`, chunks triés par alinéa ; V3 et agent sur `AGENTIC_COLLECTION`.

## Options écartées

| Option | Raison |
|---|---|
| Regex sur les titres | fragile |
| BM25 | rejeté, ADR-0019 |

## Conséquences

- + Une requête au lieu de ~30 lignes
- + Se transpose à S3 Vectors (filtres de métadonnées)
- - Suppose un découpage structurel

## Références

- APPRENTISSAGE.md §19
