# ADR-0067 — Promotion en prod : déclenchement manuel depuis `main`, bascule si vert

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0029, ADR-0058, ADR-0065 ; P6.4) | 2026-10-21 | Production (P7.5b) |

## Contexte

L'ADR-0029 prévoyait une promotion en prod « après validation manuelle ». Le dépôt est **privé**, en offre GitHub gratuite. GitHub y refuse les **relecteurs obligatoires** d'un environnement (« Please ensure the billing plan supports the required reviewers protection rule ») et la **protection de branche** (« Upgrade to GitHub Pro or make this repository public »). Sans eux, un déploiement déclenché par un push sur `main` partirait sans approbation.

## Décision

- Workflow **`deploy-prod`**, déclenché **uniquement à la main** (`workflow_dispatch`, « Run workflow » sur `main`). **Le clic est l'approbation.** Fusionner une release (PR `develop` → `main`) ne déploie rien tout seul.
- Environnement GitHub **`prod`**, réservé à la branche `main`. Le job le vérifie aussi (`if: github.ref == 'refs/heads/main'`).
- **Un seul job** : chaque job d'un environnement protégé ferait l'objet d'une approbation séparée, et le job unique garde la séquence lisible.
- La prod **ne construit jamais d'image**. Elle vérifie que l'image désignée par `infra/envs/prod/app/terraform.tfvars` existe dans ECR, c'est-à-dire qu'elle a été construite et évaluée en dev ; sinon, le job échoue.
- Séquence : `data` → `app` → `edge` (plan enregistré puis appliqué), invalidation de la page si `edge` change, version candidate, **évaluation de cette version par son numéro**, puis **bascule de l'alias `live` seulement si le garde-fou est vert**. Une étape en échec arrête le job, et l'alias ne bouge pas. Le récapitulatif l'écrit.
- **Flux de release** : PR `develop` → `main` (contrôles et plans des 10 couches), fusion, puis « Run workflow ».

## Options écartées

| Option | Raison |
|---|---|
| GitHub Pro (4 $/mois) | Donnerait les relecteurs et la protection de branche ; dépense hors budget AWS, non retenue pour la démo |
| Dépôt public | Relecteurs gratuits, mais code, plans en commentaire et identifiant de compte publics ; à revoir (SEC-F11) |
| Déploiement automatique au push sur `main` | Aucune approbation possible sur l'offre gratuite d'un dépôt privé |
| Construire l'image en prod | Ce qui tournerait en prod ne serait pas ce qui a été évalué |

## Conséquences

- + Aucune mise en prod sans geste délibéré ; une version mauvaise n'est jamais servie (garde-fou avant bascule)
- + Tant que Bedrock est suspendu, le garde-fou bloque **toute** bascule en prod : seule la version créée à la première application (version 1) reste servie
- - L'approbation repose sur la discipline : quiconque peut lancer un workflow sur le dépôt peut lancer `deploy-prod`. Le dépôt n'a qu'un mainteneur, mais avec des collaborateurs, il faudrait GitHub Pro (relecteurs)
- - Sans protection de branche, un push direct sur `main` reste possible ; il ne déploie rien, mais la release suivante l'emporterait

## Références

- APPRENTISSAGE.md §58 ; ADR-0029, ADR-0058, ADR-0065 ; [environnements et règles de protection](https://docs.github.com/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
