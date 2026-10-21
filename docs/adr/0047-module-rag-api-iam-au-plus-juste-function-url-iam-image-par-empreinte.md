# ADR-0047 — Module `rag-api` : IAM au plus juste, Function URL IAM, image par empreinte

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P3.4) |

## Contexte

La Lambda de l'agent (ADR-0024) doit appeler Bedrock (génération et embeddings via des profils `eu.`, ADR-0037/0038) et interroger l'index S3 Vectors (ADR-0042), écrire ses journaux, et être exposée en HTTPS, d'abord en appel direct signé (P3.5), puis derrière CloudFront (P4). Exigences : moindre privilège, résidence européenne des données (ADR-0030), déploiement traçable, configuration sans valeur recopiée à la main (ADR-0027).

## Décision

Module `infra/modules/rag-api`, appelé par la couche `infra/envs/dev/app` (état `dev/app/terraform.tfstate`) :

- **Rôle IAM** : confiance limitée à `lambda.amazonaws.com` avec `aws:SourceAccount` ; politique en ligne de 4 déclarations :
  - `logs:CreateLogStream`, `logs:PutLogEvents` sur **son** groupe de journaux (pas de `CreateLogGroup`) ;
  - `bedrock:InvokeModel` sur les **profils d'inférence** utilisés ;
  - `bedrock:InvokeModel` sur `arn:aws:bedrock:eu-*::foundation-model/<modèle>` **uniquement via ces profils** (`bedrock:InferenceProfileArn`) : la résidence UE est imposée par IAM ;
  - `s3vectors:QueryVectors`, `s3vectors:GetVectors` sur **l'index** seul.
- **Groupe de journaux** créé par Terraform, conservation 30 jours.
- **Fonction** : image désignée par **empreinte** (`<dépôt>@sha256:…`), ARM64, 1024 Mo, 30 s ; `reserved_concurrency` facultatif (`null` → `-1`, ADR-0043).
- **Function URL** en `AWS_IAM`, `BUFFERED` (ADR-0039).
- **Couche `dev/app`** : lit les contrats SSM `vector-store` et `container-registry` (déclarés `nonsensitive` : non secrets par conception), résout `image_tag` (dans `terraform.tfvars`, versionné) en empreinte via `data "aws_ecr_image"`, publie `/rag/dev/api/{function-name,function-arn,function-url,role-name,log-group}`.
- **checkov** : 7 exceptions inline justifiées (VPC, file de lettres mortes, signature de code, X-Ray, KMS des journaux et des variables, conservation 1 an), chacune vérifiée comme réellement nécessaire.

## Options écartées

| Option | Raison |
|---|---|
| Politiques gérées (`AWSLambdaBasicExecutionRole`, `AmazonBedrockFullAccess`) | Droits sur toutes les ressources du compte ; création de groupes de journaux |
| `bedrock:InvokeModel` sur `foundation-model/*` toutes régions | Permet d'appeler n'importe quel modèle, hors d'Europe |
| Function URL `NONE` (publique) | Contourne CloudFront et le WAF (ADR-0026) |
| Image par étiquette | La fonction pourrait changer sans modification Terraform visible |
| Lire l'état Terraform des autres couches (`terraform_remote_state`) | Couplage fort entre couches (ADR-0027) |
| Laisser Lambda créer le groupe de journaux | Conservation illimitée par défaut, droit `CreateLogGroup` nécessaire |

## Conséquences

- + Un appel non signé à la Function URL est refusé (403) ; aucune dérive après `apply` (couches `app` et `shared`)
- + Déployer = changer `image_tag` dans un commit ; retour arrière = revenir au commit précédent
- + Le rôle est la cible naturelle du coupe-circuit budgétaire (P5) via le contrat `role-name`
- - Ajouter un modèle impose d'élargir la politique (volontaire)
- - Journaux au format texte (JSON incrusté) : Logs Insights ne découvre pas les champs automatiquement ; format JSON natif à traiter en P5

## Références

- APPRENTISSAGE.md §34 ; [Profils d'inférence et IAM](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html) ; [Function URL — authentification](https://docs.aws.amazon.com/lambda/latest/dg/urls-auth.html) ; [S3 Vectors — QueryVectors](https://docs.aws.amazon.com/AmazonS3/latest/API/API_S3VectorBuckets_QueryVectors.html)
