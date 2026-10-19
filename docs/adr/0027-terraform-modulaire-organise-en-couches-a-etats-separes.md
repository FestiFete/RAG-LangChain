# ADR-0027 — Terraform modulaire, organisé en couches à états séparés

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

L'infrastructure doit être découpée, découplée, industrialisable, maintenable et évolutive.

## Décision

**Terraform** : `modules/` réutilisables (ignorant environnement et compte), `bootstrap/` (état), `shared/` (OIDC, ECR), `envs/<env>/{data,app,edge,observability}` avec **un état par couche**, contrats inter-couches par paramètres SSM ou sources de données ; versions figées, `default_tags`, état S3 chiffré et versionné avec `use_lockfile` ; contrôles fmt/validate/tflint/checkov/terraform-docs.

## Options écartées

| Option | Raison |
|---|---|
| AWS CDK | propre à AWS, CloudFormation généré moins lisible |
| AWS SAM | verbeux hors serverless classique |
| Un état unique | rayon d'impact maximal à chaque changement |

## Conséquences

- + Compétence transférable, `plan` explicite avant chaque changement, couches indépendantes
- - Plus de dossiers et d'états à gérer ; il faut amorcer le bucket d'état

## Références

- docs/architecture/07-production-aws.md
