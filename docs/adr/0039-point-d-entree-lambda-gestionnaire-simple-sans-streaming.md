# ADR-0039 — Point d'entrée Lambda : gestionnaire simple, sans streaming

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P1.4) |

## Contexte

La Lambda (ADR-0024) reçoit les requêtes d'une Function URL (événements au format 2.0) via CloudFront. Le *streaming* de réponse n'est pas pris en charge nativement par le runtime Python de Lambda : il exigerait une application web (FastAPI) et l'extension **Lambda Web Adapter**. La réponse de l'agent prend ~1.7 s en médiane (ADR-0038).

## Décision

Un **gestionnaire Lambda simple** (`rag_app.handler.handler`) qui renvoie la réponse complète en JSON :

- `POST /api/ask` `{"question": "..."}` → `200 {"answer", "sources", "request_id"}` ; `GET /api/health` → `200 {"status": "ok"}` ; 404 / 405 sinon ;
- validation : corps ≤ 4 Ko, JSON, champ `question` texte, longueur ≤ `RAG_MAX_QUESTION_CHARS` → **400** avec message explicite ;
- erreur interne → **500** générique, détail uniquement dans les journaux (aucune fuite d'ARN ou de trace) ;
- agent construit **une fois par environnement d'exécution** (réutilisé entre invocations) ;
- **journaux structurés** (une ligne JSON) : latence, outils appelés, tokens, longueur de la question (jamais son contenu).

## Options écartées

| Option | Raison |
|---|---|
| FastAPI + Lambda Web Adapter (streaming) | Gain faible pour 1.7 s de réponse ; dépendance et démarrage à froid supplémentaires. **Réversible** : la logique étant dans le paquet, un autre point d'entrée suffira |

## Conséquences

- + Point d'entrée minimal et entièrement testé (11 tests avec de faux événements de Function URL)
- + Exécutable en local : `uv run python -m rag_app.handler "question"`
- - Pas d'affichage progressif de la réponse ; code propre à Lambda (le paquet, lui, ne l'est pas)

## Références

- APPRENTISSAGE.md §25
