# ADR-0088 — Couche absente : aussi quand l'image ou les rôles à protéger manquent

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0071) | 2026-11-30 | Reconstruction (A1) |

## Contexte

Le 2026-11-30, le compte est vide (destruction intégrale du 2026-10-26). Après la remontée du socle (bootstrap, `shared`), la PR de remise à niveau (A1) avait encore **4 plans rouges**, pour trois couches dont l'amont n'existe pas :

- `envs/dev/agent`, `envs/dev/app`, `envs/prod/app` : `Error: reading ECR Images: couldn't find resource`. L'image désignée n'est pas encore construite (les dépôts ECR sont neufs) ;
- `account` : `Invalid value for variable … Au moins un rôle à protéger`. Ses rôles sont lus dans les contrats des environnements, pas encore déployés.

La règle de l'ADR-0071 ne reconnaissait que les contrats SSM introuvables.

## Décision

Une couche est « absente » (code 3 dans la CI, ⬜ dans `env.sh status`) si son **état est vide** et que **toutes** ses erreurs sont l'une de ces trois formes d'amont absent :

| Forme | Message |
|---|---|
| contrat SSM introuvable (ADR-0071) | `Error: reading SSM Parameter (…): couldn't find resource` |
| image désignée absente d'ECR | `Error: reading ECR Images: couldn't find resource` |
| aucun rôle à protéger (couche `account`) | `Au moins un rôle à protéger` |

Les autres conditions de l'ADR-0071 restent inchangées : une couche qui a des ressources, ou qui porte une autre erreur, reste un échec.

## Options écartées

| Option | Raison |
|---|---|
| Fusionner A1 avec des plans rouges « expliqués » | Contredit la règle « fusion quand la CI est verte » ; un rouge toléré finit par ne plus être lu |
| Construire les images avant de fusionner A1 | Les images doivent être construites **après** la remise à niveau des dépendances, pas avant |
| Rendre le coupe-circuit facultatif sans rôle | Change le module `budget-guard` pour un état transitoire ; la couche `account` s'applique après les environnements (`everything.sh up`) |

## Conséquences

- + La CI reste verte pendant une reconstruction, et une vraie erreur reste rouge.
- - La règle s'appuie sur trois messages d'erreur : un changement de formulation du fournisseur AWS ou du module `budget-guard` la ferait retomber en échec (fail-safe : jamais l'inverse).

## Références

- ADR-0071 ; `.github/workflows/pull-request.yml` ; `scripts/env.sh`
