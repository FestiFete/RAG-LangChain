# ADR-0001 — Corpus : la Constitution de 1958, version du 8 mars 2024

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V1 |

## Contexte

Il faut un corpus public, en français, aux réponses factuelles vérifiables, pour juger rapidement la qualité d'un RAG. Le premier PDF téléchargé (1er janvier 2015) ne contenait pas la révision de 2024 (article 34, IVG).

## Décision

Utiliser le PDF officiel du Conseil constitutionnel, **version du 8 mars 2024** (`data/constitution.pdf`).

## Options écartées

| Option | Raison |
|---|---|
| Un corpus volumineux (Code civil…) | indexation lente, débogage pénible |
| Pages web à extraire | nettoyage HTML sans rapport avec le RAG |
| Le PDF de 2015 | périmé : réponses fausses par rapport à la réalité |

## Conséquences

- + Réponses vérifiables (articles, chiffres)
- + Structure en articles exploitable pour le découpage
- - Toujours vérifier la date d'une source : un RAG n'est jamais meilleur que ses documents

## Références

- APPRENTISSAGE.md §2
