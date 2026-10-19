# ADR-0014 — Agent à outils avec premier appel imposé par le graphe

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | V3 bis |

## Contexte

L'agent libre sautait parfois la recherche et citait des pages inventées. `bind_tools(tool_choice="any")` est **ignoré** par Ollama.

## Décision

Nœud `force_search` qui fabrique un `tool_call` : `get_article` si la question cite un article, sinon `search_constitution` ; ensuite le LLM décide librement. Outil `get_article` **tolérant** (« 49-3 » → article 49).

## Options écartées

| Option | Raison |
|---|---|
| Agent libre | réponses non sourcées, citations fabriquées |
| tool_choice="any" | sans effet avec Ollama |
| Message d'erreur guidant le LLM | l'agent s'est mis à halluciner |

## Conséquences

- + Recherche 100 %, citations 11/11
- - Sur l'ancien découpage, acceptait une fausse prémisse (corrigé avec ADR-0018)

## Références

- APPRENTISSAGE.md §13
