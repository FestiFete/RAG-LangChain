# ADR-0063 — Modules de couche et contrats SSM factorisés

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0027) | 2026-10-21 | Production (P7.2b) |

## Contexte

Les racines `infra/envs/dev/*` contenaient toute la logique de leur couche, soit 274 lignes de `main.tf` :
- la lecture des contrats ;
- le câblage des variables `RAG_*` ;
- la construction des ARN Bedrock ;
- le schéma de l'index ;
- la publication du contrat.

Pour créer la prod en recopiant ces dossiers, comme décidé, cette logique aurait existé **en deux exemplaires**. Une limite ajoutée en dev et oubliée en prod aurait été une dérive silencieuse (audit : MOD-F2, TF-F3). Le motif « contrat SSM » était de plus recopié 7 fois, avec ses chemins écrits à la main des deux côtés (MOD-F1, DEC-F3).

## Décision

- **Modules de couche** `infra/layers/{data,app,edge,observability}` : chacun reprend **à l'identique** la logique de sa couche. Les valeurs invariantes (schéma de l'index, limites `RAG_*`, modèle) y sont des valeurs par défaut.
- **Racines minces** `infra/envs/<env>/<couche>` : elles ne portent plus que l'identité (backend, `environment`, ADR-0062), les fournisseurs (avec leurs étiquettes par défaut) et les valeurs propres à l'environnement (`image_tag`, `reserved_concurrency`). Les `main.tf` passent de 274 à 49 lignes au total ; il n'y a **plus aucune logique à recopier** pour la prod.
- **Modules `contract-publish` et `contract-read`** : la convention `/<projet>/<portée>/<composant>/<clé>` est écrite une seule fois, avec l'exception checkov qui l'accompagne. Ils sont utilisés par les quatre couches d'environnement, par `shared` et par `account`.
- **Blocs `moved`** dans chaque racine : l'état suit le code, et **aucune ressource n'est recréée**.
- Chemin de la page (`site_dir`) calculé depuis `path.root` : toutes les racines sont à la même profondeur, et le chemin reste identique à l'ancien (avec `path.module`, les 3 fichiers auraient été republiés).
- `terraform validate` isolé désactivé pour `infra/layers/edge` seulement. Un module qui attend un fournisseur à alias (`configuration_aliases`) ne se valide pas seul ; il est validé à travers ses racines.

## Options écartées

| Option | Raison |
|---|---|
| Une seule racine par couche, paramétrée (`-var-file`, `-backend-config`) | Contredit la décision `envs/prod/*` ; l'environnement courant devient invisible dans l'arborescence |
| Ne remonter que les invariants dans les modules existants | ~270 lignes de câblage resteraient à recopier |
| Recréer les ressources sous le nouveau chemin d'état | Interruption du service et risque inutile ; `moved` fait le même travail sans rien toucher |
| Garder les `data "aws_ssm_parameter"` dans les couches | Chemins recopiés côté lecteur ; une faute de frappe ne se voit qu'au plan |

## Conséquences

- + Plans des 6 couches : **uniquement des déplacements**, aucune ressource créée, modifiée ou détruite :
  - `data` 7, `app` 10, `edge` 20, `observability` 12, `shared` 6, `account` 3.
- + Créer la prod = recopier 4 racines minces et changer leurs valeurs ; le contrôle de l'ADR-0062 vérifie l'identité.
- - Une indirection de plus à la lecture (racine → module de couche → module).
- - Les blocs `moved` restent dans les racines dev, `shared` et `account` jusqu'à leur application partout. Une fois appliqués, on peut les retirer.

## Références

- docs/audit/2026-10-21 (MOD-F1, MOD-F2, TF-F3, DEC-F3) ; APPRENTISSAGE.md §54 ; [blocs moved](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
