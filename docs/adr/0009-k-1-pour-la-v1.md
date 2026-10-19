# ADR-0009 — k = 1 pour la V1

| Statut | Date | Phase |
|---|---|---|
| Accepté (V1 uniquement) | 2026-10-14 | V1 |

## Contexte

La comparaison k = 1, 2, 4, 8 montre une recherche identique (la bonne page est toujours en #1) mais une génération dégradée par le bruit quand k augmente.

## Décision

`K = 1` dans `config.py`.

## Options écartées

| Option | Raison |
|---|---|
| k = 4 | le bruit fait omettre des informations et confondre numéros d'article et de page |

## Conséquences

- + Meilleure génération et citations correctes (9/9)
- - Une réponse répartie sur plusieurs chunks n'en reçoit qu'un (la V3 remonte k grâce au correcteur)

## Références

- APPRENTISSAGE.md §7
