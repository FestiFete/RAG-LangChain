# ADR-0068 — Déployer et détruire un environnement (`scripts/env.sh`)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0027, ADR-0063) | 2026-10-22 | Production (P7) |

## Contexte

Il faut pouvoir **créer** un environnement complet (dev ou prod) et le **détruire** pour couper les coûts, sans retenir l'ordre des couches, ni les étapes annexes comme la copie des vecteurs et la confirmation des alertes.

La mesure des coûts au repos (Cost Explorer, 20 et 21 octobre) a révélé que l'architecture coûte **presque rien quand elle ne sert pas** :

| Poste au repos | Par mois | Retiré par un destroy |
|---|---|---|
| KMS : clés gérées par le client d'**IAM Identity Center** (eu-west-3, réplique us-west-2) | ~1,94 $ | **non** : hors projet, nécessaires au SSO |
| S3 (état, page, vecteurs) | ~0,28 $ | en partie (la page) |
| Requêtes Cost Explorer | ~0,15 $ | non |
| ECR (images) | ~0,04 $ | non (retours arrière) |
| Lambda, CloudFront, WAF (forfait gratuit), CloudWatch | ~0 $ | oui |

## Décision

`scripts/env.sh status|up|down dev|prod|all [--yes]`, lancé avec une identité administrateur :

- **`up`** : `data` → (prod : copie des vecteurs depuis dev si l'index est vide, ADR-0066) → `app` → `edge` → `observability`. Le script vérifie d'abord que l'image désignée existe dans ECR et que les clés LangFuse sont présentes ; à la fin, il signale un abonnement d'alertes à confirmer et affiche l'adresse de la démo.
- **`down`** : `observability` → `edge` → `app`, dans l'ordre inverse des contrats. Il faut retaper le nom de l'environnement pour confirmer. Le forfait CloudFront Free est **annulé immédiatement** par Terraform, avant la distribution, comme l'exige la [documentation](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html).
- **Jamais détruits** :
  - la couche `data` : les vecteurs, qu'il faudrait recalculer avec Bedrock, et qui sont protégés par `prevent_destroy` ;
  - `shared` : images et OIDC ;
  - `account` : budget et coupe-circuit ;
  - `bootstrap` : l'état.
- **Chaque couche** passe par un plan enregistré, un résumé et une confirmation, puis l'application de **ce** plan. `--yes` supprime les confirmations.
- `status` : chaque couche est déclarée « à jour », « écart » ou « absente ».

## Options écartées

| Option | Raison |
|---|---|
| Détruire aussi `data` | Sans Bedrock, les vecteurs ne peuvent pas être recalculés ; leur stockage coûte quelques centimes |
| Détruire `shared`, `account`, `bootstrap` | On perdrait les images de retour arrière, le coupe-circuit et l'état ; le gain serait nul |
| Un `terraform destroy` par couche, à la main | Ordre à retenir, étapes annexes oubliées |
| Arrêter sans détruire (désactiver la distribution) | Avec le forfait, désactiver ne coupe rien et ne retire pas tout ; la destruction est plus nette |

## Conséquences

- + Un seul geste par environnement, dans le bon ordre, avec confirmation
- + Testé à blanc : `down prod` affiche le plan (−19 ressources pour `observability`), puis s'arrête sur refus ; plans de destruction d'`edge` (−20, forfait d'abord) et d'`app` (−11) cohérents
- - **Gain financier faible** (quelques centimes par mois) : `down` sert surtout à retirer la démo d'Internet
- - Après un `up`, l'adresse CloudFront et la Function URL sont **nouvelles**, et l'abonnement aux alertes est à reconfirmer
- - Tant qu'un environnement est détruit, les plans de PR de ses couches `app`, `edge` et `observability` échouent (contrats absents) ; une fusion dans `develop` recrée dev par `deploy-dev` (sans `observability`)
- - Pour dev, l'API a refusé la souscription au forfait en P4.3 : si cela se reproduit, souscrire dans la console puis `terraform import 'module.layer.aws_pricingplanmanager_subscription.cloudfront[0]' <arn>`

## Références

- APPRENTISSAGE.md §59 ; ADR-0061, ADR-0066
