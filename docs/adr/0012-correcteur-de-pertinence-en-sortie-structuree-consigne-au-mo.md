# ADR-0012 — Correcteur de pertinence en sortie structurée, consigne « au moins une phrase »

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | V3 |

## Contexte

Le correcteur (LLM) doit produire un verdict exploitable par le code. Une consigne permissive gardait tout le bruit ; une consigne stricte écartait l'article 34 (énumération) qui contenait la réponse.

## Décision

`with_structured_output(Grade)` (Pydantic, `relevant: bool`), consigne : *true si au moins une phrase de l'extrait contient directement l'information*, `num_predict=50`.

## Options écartées

| Option | Raison |
|---|---|
| Consigne « même partiellement » | complaisance : tout est jugé pertinent |
| Consigne stricte | rejette les énumérations |
| Champ « justification » avant le verdict | aucun gain mesuré |

## Conséquences

- + 0 bon chunk écarté, 1 bruit gardé sur 24
- - Un appel LLM par chunk

## Références

- APPRENTISSAGE.md §9, §12
