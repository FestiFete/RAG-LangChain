# ADR-0015 — LangFuse Cloud plutôt qu'auto-hébergé

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | V4 |

## Contexte

LangFuse auto-hébergé (v3+) lance 6 conteneurs (Postgres, ClickHouse, Redis, MinIO…), trop pour un Mac de 16 Go déjà saturé.

## Décision

**LangFuse Cloud** (offre Hobby, région UE), clés dans `.env` (exclu de git).

## Options écartées

| Option | Raison |
|---|---|
| Auto-hébergement Docker | plusieurs Go de mémoire, risque de blocages |

## Conséquences

- + Aucune charge locale ; code identique (seule `LANGFUSE_BASE_URL` change)
- - Traces hébergées chez un tiers (données publiques ici)

## Références

- APPRENTISSAGE.md §14
