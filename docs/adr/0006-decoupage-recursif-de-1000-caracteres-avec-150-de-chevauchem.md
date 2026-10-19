# ADR-0006 — Découpage récursif de 1000 caractères avec 150 de chevauchement

| Statut | Date | Phase |
|---|---|---|
| Remplacé par ADR-0018 | 2026-10-14 | V1 |

## Contexte

Il faut découper le texte en chunks assez petits pour une recherche précise, assez grands pour rester compréhensibles.

## Décision

`RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)` : 117 chunks.

## Options écartées

| Option | Raison |
|---|---|
| Découpage par article | plus précis mais spécifique ; reporté en exercice |
| Découpage sémantique | plus lent et complexe |

## Conséquences

- + Technique universelle, paramètres pédagogiques
- - Des chunks mêlant plusieurs articles et des en-têtes « 8 mars 2024 N » dans 40 chunks

## Références

- APPRENTISSAGE.md §3
