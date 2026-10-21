# ADR-0065 — Versions Lambda et alias `live` : évaluer avant de servir

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0058) | 2026-10-21 | Production (P7.4) |

## Contexte

La Function URL servait `$LATEST`. Un `terraform apply` mettait donc la nouvelle image en service **immédiatement**, et le garde-fou qualité ne l'évaluait qu'**après** (audit : REL-F4, OPS-F2). Un retour arrière demandait une PR, un passage complet du pipeline et un redéploiement. La prod réutilisera les mêmes modules.

## Décision

- **`publish = true`** : chaque déploiement publie une **version** immuable et numérotée de la Lambda.
- **Alias `live`**, porté par la Function URL (donc par CloudFront). Les autorisations de CloudFront visent l'alias. Terraform **crée** l'alias, mais ne le **déplace** jamais (`ignore_changes = [function_version]`).
- **Mise en service par la CI**, avec `scripts/lambda-release.sh` :
  1. `candidate` : publie la version ; si rien n'a changé, la dernière est renvoyée, la commande peut donc être rejouée ;
  2. évaluation de **cette version, appelée par son numéro** (`evaluate.py lambda --gate --qualifier N`, appel direct qui ne passe pas par la Function URL), **avant** toute bascule ;
  3. `promote` : l'alias pointe vers la version. Le numéro précédent est affiché, avec la commande de retour arrière.
- **Politique par environnement** :
  - **dev** : la bascule a lieu même si le garde-fou échoue. Le workflow reste rouge, et dev reste utilisable pendant la suspension de Bedrock ;
  - **prod** (P7.5) : la bascule n'aura lieu que si le garde-fou est vert.
- **Retour arrière** : `scripts/lambda-release.sh rollback <env> <version>`. Il prend quelques secondes, sans reconstruction ni redéploiement.
- Le nom de l'alias est une **convention** (`live`), valeur par défaut des deux côtés (`rag-api.alias_name`, `layers/edge.api_function_alias`). En faire une clé de contrat aurait fait échouer le plan de PR de la couche edge, puisque la clé ne serait publiée qu'après la fusion.

## Options écartées

| Option | Raison |
|---|---|
| Terraform déplace l'alias (`function_version` suivi) | L'alias bascule à l'apply, avant toute évaluation : on retombe dans le problème |
| Deux applies (`-var live_version=…`) | Désigner la version servie dans `terraform.tfvars` exigerait une PR par bascule et par retour arrière |
| CodeDeploy (canari pondéré, retour arrière sur alarme) | Peu significatif au trafic d'une démo ; une application et un rôle de plus |
| Second alias `candidate` avec sa propre Function URL | Une deuxième URL publique à protéger ; l'appel direct par numéro suffit à l'évaluation |
| Bloquer la bascule en dev aussi | Tant que Bedrock est suspendu, aucune nouvelle version ne serait servie en dev |

## Conséquences

- + Une version mauvaise peut être **évaluée sans être servie**, et un retour arrière ne prend que quelques secondes.
- + L'appel par numéro est vérifié : `invoke(qualifier="$LATEST")` renvoie le 503 « en pause » attendu.
- - Premier déploiement : la Function URL change d'adresse (elle passe sur l'alias). CloudFront suit par le contrat dans le même workflow, avec une interruption de quelques minutes en dev.
- - Les versions s'accumulent. Une version dont l'image a été expirée d'ECR (10 images gardées) ne peut plus servir de retour arrière.
- - Le déplacement de l'alias est hors de Terraform. C'est voulu : `ignore_changes` empêche Terraform de le défaire.

## Références

- docs/audit/2026-10-21 (REL-F4, OPS-F2) ; APPRENTISSAGE.md §56 ; [alias Lambda](https://docs.aws.amazon.com/lambda/latest/dg/configuration-aliases.html)
