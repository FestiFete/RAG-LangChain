# ADR-0051 — WAF et forfait CloudFront gratuit

| Statut | Date | Phase |
|---|---|---|
| Accepté (modifie ADR-0050) | 2026-10-19 | Production (P4.3) |

## Contexte

La couche 1 de la défense en profondeur (ADR-0026) est un WAF devant CloudFront. En paiement à l'usage, un web ACL de 5 règles coûte ≈ 10 $/mois, la plus grosse ligne de la facture de la démo. Le **forfait CloudFront gratuit** (« flat-rate Free ») inclut CDN + WAF à 0 $/mois, sans dépassement facturé (1 M de requêtes et 100 Go par mois ; requêtes bloquées non décomptées), au prix de contraintes de configuration découvertes une à une :

| Refus constaté | Cause | Révélé par |
|---|---|---|
| Distribution et WAF « not eligible » | politiques de cache et d'en-têtes **personnalisées** | tableau des fonctionnalités du forfait |
| WAF | filtre de portée **`byte match`** (limite de débit restreinte à `/api/`) | console : « configuration not available in this tier: byte match » |
| Distribution | classe de prix **`PriceClass_100`** (le forfait couvre tous les points de présence) | plan Terraform après souscription dans la console (`PriceClass_All`) |
| `CreateSubscription` par l'API alors que la console acceptait | la console ajuste la classe de prix sans le dire | idem |

## Décision

- **Module `infra/modules/web-acl`** (portée `CLOUDFRONT`, fournisseur `us-east-1`), 4 règles : réputation IP (AWS), **limite de 30 requêtes par IP sur 5 min (tous chemins)**, `AWSManagedRulesCommonRuleSet`, `AWSManagedRulesKnownBadInputsRuleSet` ; métriques et échantillons de requêtes activés.
- **Forfait Free** : `aws_pricingplanmanager_subscription` (`plan_family = "CloudFront"`, `plan_tier = "FREE"`, distribution + web ACL), souscrit dans la console puis **importé** (bloc `import`, `imports.tf`) ; variable `pricing_plan_tier` (`null` = paiement à l'usage).
- **Distribution** (modifie ADR-0050) : politiques **gérées** uniquement : `Managed-CachingOptimized` (page, 24 h, **invalidation** par `scripts/invalidate-web.sh` à chaque déploiement de `web/`), `Managed-CachingDisabled` (API), `Managed-SecurityHeadersPolicy` (HSTS 1 an, `X-Frame-Options: SAMEORIGIN`, `nosniff`, `Referrer-Policy`, `X-XSS-Protection`) ; **CSP dans la page** (`<meta http-equiv>`, ADR-0049) ; `PriceClass_All`.

## Options écartées

| Option | Raison |
|---|---|
| Paiement à l'usage, configuration d'origine (CSP en en-tête, cache 5 min, limite sur `/api/` seulement) | ≈ 10 $/mois |
| Paiement à l'usage, WAF allégé (3 règles) | ≈ 8 $/mois, sans le plafond « sans dépassement » |
| Forfait Pro (filtres de portée autorisés) | Payant ; les politiques personnalisées restent exclues |
| Garder l'abonnement hors de Terraform | Non reproductible pour la prod ; dérive invisible |

## Conséquences

- + CDN + WAF à **0 $/mois**, aucune facture possible côté CloudFront/WAF même en cas d'attaque (7ᵉ garde-fou de coût)
- + Vérifié : forfait `ACTIVE`, WAF 927 WCU, plans « No changes » sur `edge`, `app`, `shared`
- - La limite par IP compte **toutes** les requêtes (une visite = 3 requêtes) : ~27 questions par IP sur 5 min
- - CSP en `<meta>` : `frame-ancestors` inopérant (compensé par `X-Frame-Options: SAMEORIGIN`) ; HSTS 1 an au lieu de 2
- - Page en cache 24 h : invalidation obligatoire à chaque déploiement (automatisée en P6)
- - Échantillons du WAF (IP, URL, en-têtes, pas le corps) conservés 3 h en us-east-1 ; journaux WAF et CloudFront non inclus dans le forfait Free
- - Tant que le forfait est actif, le WAF ne peut pas être retiré ni la distribution supprimée (forfait Free : annulation immédiate)

## Références

- APPRENTISSAGE.md §38 ; [Forfaits CloudFront à prix fixe](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) ; [`aws_pricingplanmanager_subscription`](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/pricingplanmanager_subscription)
