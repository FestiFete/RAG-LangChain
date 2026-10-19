# ADR-0041 — État Terraform : bucket S3 amorcé, SSE-S3, verrouillage natif

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P2.2) |

## Contexte

L'état Terraform doit être partagé (poste local, CI) et protégé (il décrit toute l'infrastructure). Le bucket qui le stocke doit lui-même être créé par Terraform : problème de l'œuf et de la poule.

## Décision

- Couche **`infra/bootstrap`** : bucket `rag-tfstate-<compte>-eu-west-3`, créé avec un **état local** puis son propre état **migré dans le bucket** (`terraform init -migrate-state`) ;
- protections : accès public bloqué (4 réglages), ACL désactivées (`BucketOwnerEnforced`), **versionnage** (anciennes versions expirées après 90 jours), **HTTPS obligatoire** (politique de refus), `prevent_destroy` ;
- chiffrement **SSE-S3** ; règle du projet : **aucun secret dans l'état** (les secrets sont créés hors Terraform dans SSM) ;
- verrouillage **natif S3** (`use_lockfile = true`, Terraform ≥ 1.10), sans table DynamoDB ;
- une clé d'état par couche (`bootstrap/…`, puis `dev/data/…`, `dev/app/…`).

## Options écartées

| Option | Raison |
|---|---|
| État local ou commité | Non partageable, risque de perte, secrets potentiels dans git |
| Table DynamoDB pour le verrou | Inutile depuis Terraform 1.10 (verrouillage natif S3, l'ancienne méthode est dépréciée) |
| Clé KMS dédiée | ~1 $/mois sans bénéfice tant que l'état ne contient aucun secret |
| Journalisation des accès S3, réplication inter-régions | Bucket mono-utilisateur (CloudTrail suffit) ; versionnage suffisant pour une démo |

## Conséquences

- + Aucun état sur le poste ; reprise possible après une erreur (versions) ; écritures concurrentes impossibles
- + Vérifié auprès d'AWS : versionnage `Enabled`, `AES256`, accès public bloqué, requête HTTP refusée (403)
- - Le nom du bucket est écrit en dur dans chaque bloc `backend` (Terraform n'accepte pas de variables dans ce bloc)

## Références

- APPRENTISSAGE.md §27 ; [infra/bootstrap](../../infra/bootstrap/README.md)
