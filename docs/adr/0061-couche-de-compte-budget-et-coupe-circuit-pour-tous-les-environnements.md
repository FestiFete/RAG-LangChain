# ADR-0061 — Couche de compte : budget et coupe-circuit pour tous les environnements

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0054, ADR-0027) | 2026-10-21 | Production (P7.1b) |

## Contexte

Le budget mensuel et le coupe-circuit (ADR-0054) portent sur **tout le compte**, mais ils étaient déclarés dans la couche `envs/dev/observability`. Ils ne protégeaient donc que `rag-dev-api`, et leurs noms étaient ceux de dev. L'audit (P7.0 : ARC-F2, MOD-F7, TF-F4, COST-F1, REL-F7) a relevé qu'en recopiant cette couche pour la prod, comme décidé, on créerait **un second budget de compte** et un second coupe-circuit, chacun ne protégeant que son propre rôle. Terraform ne signalerait aucune erreur.

## Décision

- Nouvelle couche **`infra/account`** (état `account/terraform.tfstate`), appliquée **à la main par l'administrateur**, comme `shared` : la CI ne peut pas désarmer ce qui la surveille (ADR-0060). Elle figure dans la matrice des plans de PR.
- Elle porte le module `budget-guard` sous des noms de compte : `rag-account-monthly`, `rag-account-deny-bedrock`, `rag-account-budgets-action`.
- **Rôles protégés lus dans les contrats** `/rag/<env>/api/role-name` des environnements listés (`environments = ["dev"]` aujourd'hui, `"prod"` ajouté à la création de la prod).
- **Sujet SNS propre au compte** (`rag-account-budget`), publié par Budgets seulement. Le sujet des alarmes de dev n'accepte plus que CloudWatch.
- Les anciennes ressources `rag-dev-*` sont **recréées** sous les nouveaux noms, puis supprimées de la couche dev. Elles ne sont pas migrées d'un état à l'autre : AWS recalcule la dépense du mois à partir des données de coût, rien n'est perdu.
- Contrat publié : `/rag/account/{budget-name,budget-action-id,budget-topic-arn}`.

## Options écartées

| Option | Raison |
|---|---|
| Garder le budget en dev et lui passer les rôles des deux environnements | dev porterait une responsabilité de prod ; ordre de déploiement inversé |
| Migrer l'état (`removed` et `import`) en gardant les noms `rag-dev-*` | Noms trompeurs pour un objet de compte ; migration plus risquée qu'une recréation |
| Un budget par environnement | Les coûts Bedrock ne sont pas attribuables par environnement (profils d'inférence système, non étiquetables : COST-F1) ; à revoir avec des profils d'inférence applicatifs ou un compte prod séparé |
| Réutiliser le sujet SNS de dev | La couche de compte dépendrait d'un environnement |

## Conséquences

- + Un seul budget de compte et un seul coupe-circuit, qui protégeront `rag-dev-api` et `rag-prod-api`
- + Couper la prod pour un emballement de dev reste possible, mais c'est **voulu** : le budget est celui du compte
- + La CI ne peut ni modifier le budget, ni détacher `rag-account-deny-bedrock` (motif `rag-*-deny-bedrock`, ADR-0060)
- - Une confirmation d'abonnement e-mail de plus (nouveau sujet)
- - Fenêtre de dépassement inchangée (délai de facturation de Budgets, COST-F2) : traitée à part

## Références

- docs/audit/2026-10-21 (ARC-F2, MOD-F7, TF-F4) ; APPRENTISSAGE.md §52 ; ADR-0054
