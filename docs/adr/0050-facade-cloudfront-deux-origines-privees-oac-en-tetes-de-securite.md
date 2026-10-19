# ADR-0050 — Façade CloudFront : deux origines privées (OAC), en-têtes de sécurité

| Statut | Date | Phase |
|---|---|---|
| Accepté (modifié par ADR-0051 : politiques gérées, CSP dans la page, `PriceClass_All`, pour le forfait gratuit) | 2026-10-19 | Production (P4.2) |

## Contexte

La démo publique doit servir la page (P4.1) et l'API (P3) sous **une seule adresse**, sans que le bucket ni la Function URL soient joignables directement (ADR-0024, couche 2 de la défense en profondeur, ADR-0026), et avec des protections navigateur.

## Décision

Module `infra/modules/frontend`, appelé par la couche `infra/envs/dev/edge` (état `dev/edge/terraform.tfstate`), qui lit le contrat `/rag/dev/api/*` et publie `/rag/dev/edge/*` :

- **bucket privé** (accès public bloqué, ACL désactivées, SSE-S3) ; politique : `s3:GetObject` pour `cloudfront.amazonaws.com` **si** `AWS:SourceArn` = cette distribution, refus hors TLS ; fichiers de `web/` envoyés par Terraform (`etag` = MD5) ;
- **deux OAC** (`s3` et `lambda`, signature `always`, SigV4) ;
- comportements : `/*` → bucket, cache court (5 min, politique dédiée) ; `/api/*` → Function URL, `Managed-CachingDisabled` + `Managed-AllViewerExceptHostHeader` (tous les en-têtes sauf `Host`, dont `x-amz-content-sha256`) ; politiques gérées retrouvées **par leur nom** ;
- **Function URL** : `lambda:InvokeFunctionUrl` (`function_url_auth_type = AWS_IAM`) et `lambda:InvokeFunction` (`invoked_via_function_url = true`) accordés à `cloudfront.amazonaws.com` pour **cette** distribution seulement ;
- **en-têtes de sécurité** sur toutes les réponses : CSP `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`, HSTS 2 ans, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` ;
- HTTP → HTTPS (301) ; HTTP/2 et HTTP/3 ; `PriceClass_100` ; certificat par défaut `*.cloudfront.net` (ADR-0032) ;
- checkov : 5 exceptions justifiées (journaux CloudFront, bascule d'origine, restriction géographique, TLS minimal et préchargement HSTS impossibles sans domaine propre) ; 7 exceptions prévues retirées car inutiles.

## Options écartées

| Option | Raison |
|---|---|
| Site S3 public (« static website hosting ») | Bucket public, HTTP seulement, pas d'en-têtes de sécurité |
| OAI (ancienne identité d'accès à l'origine) | Remplacée par l'OAC ; ne couvre pas les Function URL |
| Function URL publique (`NONE`) derrière CloudFront | Joignable en contournant CloudFront et le WAF |
| Deux distributions (page, API) | CORS, deux adresses ; même origine plus simple et plus sûre |
| `Managed-AllViewer` pour l'API | Transmet `Host` : la Function URL refuse la requête |
| Envoi des fichiers par la CI (`aws s3 sync`) | Possible en P6 ; Terraform suffit pour 3 fichiers et rend chaque modification visible au plan |

## Conséquences

- + Vérifié : page et API via CloudFront (200) ; accès direct au bucket et à la Function URL → 403 ; POST sans empreinte → 403 ; HTTP → 301 ; « No changes » sur `edge` et `app`
- + Une seule origine pour le navigateur : pas de CORS, CSP `connect-src 'self'`
- - Modifier la page = `terraform apply` de la couche `edge` ; visible après 5 min au plus (pas d'invalidation)
- - Sans WAF jusqu'à P4.3 : fenêtre d'exposition à refermer immédiatement

## Références

- APPRENTISSAGE.md §37 ; [OAC pour Lambda](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html) ; [OAC pour S3](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)
