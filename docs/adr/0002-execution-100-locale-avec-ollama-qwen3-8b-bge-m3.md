# ADR-0002 — Exécution 100 % locale avec Ollama (qwen3:8b, bge-m3)

| Statut | Date | Phase |
|---|---|---|
| Remplacé par ADR-0022 (en production) | 2026-10-14 | V1 |

## Contexte

Projet d'apprentissage sur un Mac M5 de 16 Go, sans clé API. Il faut un LLM de génération et un modèle d'embedding performant en français.

## Décision

Générer avec **qwen3:8b** (mode réflexion désactivé) et vectoriser avec **bge-m3**, servis localement par **Ollama**.

## Options écartées

| Option | Raison |
|---|---|
| API Claude/OpenAI | clé et coût, données hors machine |
| qwen3.5:4b | suit moins bien la consigne « contexte uniquement » |

## Conséquences

- + Gratuit, privé, sans dépendance externe
- + Interchangeable en une ligne avec LangChain
- - Limites d'un modèle de 8B (contextes longs, fausses prémisses)
- - Mémoire du Mac saturée lors de longues campagnes d'évaluation

## Références

- APPRENTISSAGE.md §0, §6
