# ADR-0042 — Accès à S3 Vectors : identifiants déterministes et sur-échantillonnage

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P2.4) |

## Contexte

Le paquet doit lire et alimenter l'index S3 Vectors créé par Terraform (ADR-0023, couche `dev/data`). Trois constats pendant la mise en œuvre :
1. ré-indexer sans précaution créerait des **doublons** ;
2. S3 Vectors ne fait que des requêtes **par vecteur** (pas de lecture par métadonnée seule) ;
3. la recherche est **approximative** : avec `topK = 4`, seules **82 %** des requêtes mesurées (90 requêtes) renvoient 4 résultats (minimum 2).

## Décision

`S3VectorsArticleStore` (interface `ArticleStore`, ADR-0036) :

- **identifiants déterministes** `<texte>--article-<n>--alineas-<a-b>` : `put_vectors` crée ou remplace ; les vecteurs absents du corpus courant sont supprimés → ingestion **idempotente** ;
- **garde-fou** avant ingestion : dimension produite par le modèle d'embedding = dimension de l'index ;
- `create_index_if_not_exist = False` : l'index appartient à Terraform ;
- `get_article` : requête « ARTICLE N » **filtrée** au format natif (`{"$and": [{"article": {"$eq": n}}, {"texte": {"$eq": "Constitution de 1958"}}]}`), jusqu'à 10 chunks, triés par alinéa ;
- `search` : **sur-échantillonnage ×2** (`topK = 2k`, on garde les k premiers) → 4 résultats dans **100 %** des requêtes mesurées.

## Options écartées

| Option | Raison |
|---|---|
| Identifiants aléatoires (par défaut) | Doublons à chaque ré-indexation |
| Vider l'index avant chaque ingestion | Fenêtre pendant laquelle la recherche est vide ou partielle |
| `topK = k` | Résultats manquants dans 18 % des requêtes |

## Conséquences

- + Équivalence avec Chroma (même modèle) : même #1 pour 30/30 questions, mêmes 4 résultats pour 29/30, recherches d'article identiques (6/6)
- + Agent en configuration de production : recherche 100 %, mots-clés 13/13, citations 10/10
- - Le sur-échantillonnage double la taille de chaque requête (coût négligeable à cette échelle)

## Références

- APPRENTISSAGE.md §29 ; `compare_stores.py`
