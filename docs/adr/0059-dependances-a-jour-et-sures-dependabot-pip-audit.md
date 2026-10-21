# ADR-0059 — Dépendances à jour et sûres (Dependabot, pip-audit)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0045, ADR-0057, ADR-0058) | 2026-10-21 | Production (P6.5) |

## Contexte

Tout est figé : actions par SHA (ADR-0057), images de base par empreinte (ADR-0045), `uv.lock`, verrous Terraform, révisions pre-commit. C'est la condition de la reproductibilité, mais une version figée **vieillit sans prévenir**. L'analyse d'ECR ne couvre que les paquets du système (P3.3), et `pip-audit` n'avait été lancé qu'une fois, à la main.

Premier lancement de `pip-audit` sur les dépendances de production (2026-10-21) : **`certifi` 2026.7.22 vulnérable** (PYSEC-2026-4320 / GHSA-6q48-6c7w-9gw2). Le magasin de certificats contenait la racine emSign ECC G3, dont huit intermédiaires ont des clés privées compromises : interception TLS possible par un attaquant placé sur le réseau. Dans l'image, `certifi` sert à `httpx` (LangChain, LangFuse).

Deux points de fonctionnement sont aussi apparus :
- La branche par défaut du dépôt était `main` (au commit initial). Or Dependabot lit sa configuration sur la branche par défaut.
- Une PR qui désignerait une image **pas encore construite** aurait un plan `app` en échec (`data "aws_ecr_image"`).

## Décision

- **`pip-audit` en hook pre-commit** : dépendances de **production** (`uv export --no-default-groups`), `--strict`, version figée (2.10.1). Il s'exécute au poste quand `uv.lock` ou `pyproject.toml` change, et sur tout le dépôt dans la CI (ADR-0057) ;
- **certifi → 2026.10.19** ;
- **Dependabot** (`.github/dependabot.yml`), PR vers `develop`, hebdomadaires (pre-commit : mensuelles), **regroupées**, avec un **délai de 7 jours** avant de proposer une nouvelle version :
  - actions GitHub (SHA et commentaire de version) ;
  - images de base (empreintes, en restant sur Python 3.13) ;
  - uv (mineures et correctifs groupés) ;
  - Terraform (une PR par fournisseur pour toutes les couches et modules) ;
  - hooks pre-commit ;
- **alertes Dependabot** et **PR de sécurité automatiques** activées : elles couvrent tout `uv.lock`, y compris les groupes local et lab, et n'attendent pas le délai ;
- **branche par défaut = `develop`** ; `main` reste la branche des versions de prod (P6.4) ;
- **image en deux temps** dans `deploy-dev` : à la fusion d'un commit qui modifie les fichiers de l'image, la CI construit **aussi l'image de ce commit**, puis une PR suivante la **désigne** (`image_tag`), avec un plan vert, et sa fusion la déploie. Le principe GitOps (ADR-0058) est inchangé : seul `terraform.tfvars` décide de ce qui tourne ;
- **observability reste appliquée à la main** jusqu'à l'audit (P7) : cette couche peut couper Bedrock, elle mérite une application consciente.

## Options écartées

| Option | Raison |
|---|---|
| `pip-audit` sur tous les groupes, bloquant | Les outils du laboratoire ne sont pas exposés ; ils restent couverts par les alertes Dependabot, qui préviennent sans bloquer |
| Renovate | Plus riche (mises à jour des versions écrites dans les workflows), mais une application tierce de plus ; Dependabot est intégré et suffit |
| Aucun délai (`cooldown`) | Une version piégée publiée sur un registre est souvent retirée en quelques jours |
| Fusion automatique des PR Dependabot | Une mise à jour change le code exécuté : relecture humaine, même brève |
| Construire et pousser l'image dans le workflow des PR | Le code d'une PR n'est pas relu : il ne doit pas obtenir de droits d'écriture (ADR-0056) |
| Image désignée dans la même PR que sa modification | Le plan de la PR ne peut pas lire une image qui n'existe pas encore |

## Conséquences

- + Une version qui vieillit ou devient vulnérable produit une PR, contrôlée comme les autres (pre-commit, pip-audit, plans)
- + Le premier lancement de `pip-audit` a trouvé et fait corriger une vraie faille
- + Contre-épreuve : le hook échoue sur l'ancien `uv.lock` et passe sur le nouveau
- - Les versions écrites dans les workflows (Terraform, tflint, terraform-docs, checkov, uv, pip-audit) ne sont pas suivies par Dependabot : à relever à la main, à l'audit (P7)
- - Une modification de l'image demande **deux** PR (la construire, puis la désigner)
- - `pip-audit` interroge une base en ligne : un contrôle peut échouer si elle est injoignable
- **Observé à l'activation (2026-10-21)** :
  - PR de sécurité Dependabot pour certifi (#5) : doublon de la correction trouvée par pip-audit, et réécriture de `uv.lock` par une version d'uv plus ancienne (`revision` 5 → 3, `default-groups` supprimé) → fermée. À surveiller sur les prochaines PR uv ;
  - PR des images (#6) : uv 0.13.4 (corrige [GHSA-hq85-5cpj-mr62](https://github.com/astral-sh/uv/security/advisories/GHSA-hq85-5cpj-mr62), la même autorité compromise) et nouvelle empreinte de `lambda/python:3.13`, vérifiées contre les registres (`docker buildx imagetools inspect`). **Le délai de 7 jours ne s'applique pas** à ces images : les registres ne donnent pas de date de publication ;
  - scan ECR de la nouvelle image : 12 élevées / 20 moyennes, comme avant. La nouvelle base AWS ne corrige pas encore les paquets système ;
  - flux en deux temps vérifié : #4 et #6 construisent les images (`537a58fef362`, `15d3e81d86af`), #7 désigne la seconde → Lambda sur `sha256:ef6b023e…`

## Références

- APPRENTISSAGE.md §49 ; [options de dependabot.yml](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference) ; [GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2) ; [pip-audit](https://github.com/pypa/pip-audit)
