# ADR-0062 — Identité des couches vérifiée (clé d'état, environnement, imports)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0027, ADR-0028) | 2026-10-21 | Production (P7.2a) |

## Contexte

La prod sera créée en recopiant les dossiers `infra/envs/dev/*` vers `infra/envs/prod/*` (décision P7). L'audit (TF-F1, TF-F2) a relevé trois pièges de cette copie, qui ne produisent **aucune erreur Terraform** :

1. la clé d'état écrite dans `backend.tf` (`dev/app/terraform.tfstate`) : le plan de prod tournerait contre l'**état de dev**, et proposerait de remplacer `rag-dev-*` par `rag-prod-*` ;
2. `environment = "dev"` comme valeur par défaut : la racine prod lirait et écrirait `/rag/dev/*` ;
3. le bloc `import` de l'abonnement CloudFront de dev (`edge/imports.tf`) : il importerait la ressource de dev dans l'état de prod. Deux états géreraient alors le même abonnement.

## Décision

- **Contrôle `scripts/check_layer_identity.py`**, en hook pre-commit, donc exécuté aussi dans la CI. Il vérifie que :
  - la clé d'état correspond au chemin (`infra/envs/<env>/<couche>` → `<env>/<couche>/terraform.tfstate`, `infra/<couche>` → `<couche>/terraform.tfstate`) ;
  - `environment` n'a **pas de valeur par défaut** et vaut, dans `terraform.tfvars`, l'environnement du chemin ;
  - aucun bloc `import` ne reste dans `infra/envs`.
- `environment` est **validé** (`dev` ou `prod`) dans chaque racine d'environnement.
- **`edge/imports.tf` supprimé.** L'import a été fait en P4.3 (ADR-0051) et un bloc `import` exécuté ne sert plus à rien. Pour la prod, l'abonnement au forfait sera de nouveau une opération ponctuelle : souscription dans la console, bloc `import` temporaire, puis retrait du bloc.
- `backend.tf` reste **explicite** : `terraform init` ne demande aucun argument.

## Options écartées

| Option | Raison |
|---|---|
| Backend partiel (`backend "s3" {}` et `-backend-config`) | Recommandation littérale de l'audit. Supprime la clé écrite, mais chaque `init` (à la main pour shared et account, dans les scripts, dans la CI) doit recevoir les bons arguments, et il faut `init -reconfigure` en local. Le contrôle obtient la même garantie sans cette friction |
| Terragrunt, Terraform Stacks | Un outil de plus pour deux environnements |
| Espaces de travail (`terraform workspace`) | Un seul dossier pour deux environnements : l'environnement courant est invisible dans le code, et l'erreur est facile |

## Conséquences

- + **Contre-épreuve** : une copie brute de `envs/dev` vers `envs/prod` donne 8 erreurs (4 clés d'état, 4 environnements), le commit est refusé
- + Aucune migration d'état ; plans des 4 couches dev : « No changes »
- - La règle se limite au chemin : elle n'empêche pas une erreur de valeur (un nom de ressource écrit en dur) ; ce point relève des modules de couche (P7.2b)

## Références

- docs/audit/2026-10-21 (TF-F1, TF-F2) ; APPRENTISSAGE.md §53 ; ADR-0051 (import du forfait CloudFront)
