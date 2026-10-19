# ADR-0044 — Registre d'images : un dépôt ECR partagé, étiquettes immuables

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P3.2) |

## Contexte

La Lambda est déployée sous forme d'**image de conteneur** (ADR-0024) : il faut un registre dans le compte et la région de la fonction. Dev et prod sont dans le même compte (ADR-0028). Exigences : ce qui tourne en prod doit être **exactement** ce qui a été testé en dev ; le registre ne doit pas grossir indéfiniment ; seules nos fonctions doivent pouvoir lire les images.

## Décision

Module `infra/modules/container-registry`, appelé par la couche **`infra/shared`** (état `shared/terraform.tfstate`) :

- **un seul dépôt `rag-api`** pour dev et prod : une image est construite une fois, puis **promue** (même empreinte) ;
- étiquettes **`IMMUTABLE`** (étiquette = SHA du commit, jamais `latest`) ;
- **analyse de vulnérabilités** à chaque envoi (analyse basique, gratuite) ;
- chiffrement **KMS avec la clé gérée par AWS** (`aws/ecr`) : pas de frais mensuels, déchiffrements tracés dans CloudTrail ;
- **cycle de vie** : images sans étiquette supprimées après 1 jour ; 10 images conservées au plus ;
- **politique du dépôt** déclarée dans Terraform : `lambda.amazonaws.com` peut lire (`ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer`) **uniquement** pour `arn:aws:lambda:<région>:<compte>:function:rag-*` (protection contre le *confused deputy*) ;
- **contrat SSM** `/rag/shared/container-registry/{repository-name,repository-url,repository-arn}` pour les couches `app`.

## Options écartées

| Option | Raison |
|---|---|
| Un dépôt par environnement | Oblige à reconstruire ou recopier l'image : la prod ne serait plus garantie identique au dev |
| Étiquettes modifiables (`latest`) | Deux environnements peuvent pointer vers des images différentes sans que rien ne le montre |
| Clé KMS dédiée (gérée par le client) | ~1 $/mois sans bénéfice ici (pas de partage inter-comptes, image d'un code public) |
| SSE-S3 (`AES256`) | Équivalent en coût, mais sans trace CloudTrail des déchiffrements (constat checkov CKV_AWS_136) |
| Laisser Lambda créer la politique du dépôt | Ajout implicite au premier déploiement → dérive Terraform, condition non maîtrisée |
| Analyse avancée (Amazon Inspector) | Payante ; l'analyse basique suffit pour une démo |

## Conséquences

- + Promotion dev → prod par empreinte ; retour arrière = redéployer une étiquette précédente
- + Coût quasi nul (~0,10 $/Go/mois ; image estimée à ~300 Mo)
- - Le chiffrement n'est pas modifiable après création (changer = recréer le dépôt)
- - Une image en prod plus ancienne que les 10 dernières serait supprimée par le cycle de vie : la CI (P6) déploie régulièrement la prod ; protéger les étiquettes de prod si nécessaire

## Références

- APPRENTISSAGE.md §31 ; [Permissions ECR pour Lambda](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html) ; [Cycle de vie ECR](https://docs.aws.amazon.com/AmazonECR/latest/userguide/LifecyclePolicies.html)
