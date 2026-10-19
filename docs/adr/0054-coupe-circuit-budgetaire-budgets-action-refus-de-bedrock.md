# ADR-0054 — Coupe-circuit budgétaire : AWS Budgets Action qui refuse Bedrock

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0026) | 2026-10-19 | Production (P5.3) |

## Contexte

La couche 6 de la défense en profondeur (ADR-0026) doit arrêter la dépense **même si toutes les autres couches ont cédé** (WAF contourné par une attaque distribuée, réservation d'exécutions en attente du quota, alarme non lue). Le poste de coût variable est Bedrock (~99 % du coût par question, ADR-0048).

## Décision

Module `infra/modules/budget-guard`, appelé par la couche `envs/dev/observability` :

- **budget mensuel du compte** `rag-dev-monthly` : 20 $, en consommation **brute** (`include_credit = false`, `include_refund = false` : des crédits masqueraient la dépense réelle) ; alertes SNS à 50 % et 80 % de la dépense réelle et à 100 % de la prévision ;
- politique **`rag-dev-deny-bedrock`** (`Deny` sur `bedrock:InvokeModel*`, `Converse*`), attachée à rien par défaut ;
- **Budgets Action** `APPLY_IAM_POLICY`, approbation **AUTOMATIC**, à 100 % de la dépense réelle : attache la politique au rôle `rag-dev-api` (contrat `/rag/dev/api/role-name`) ; notification SNS ;
- rôle d'exécution endossé par `budgets.amazonaws.com` (`aws:SourceAccount`), dont l'**unique** droit est `iam:AttachRolePolicy`/`DetachRolePolicy` sur le rôle protégé, **condition** `iam:PolicyARN` = la politique de refus ;
- rétablissement après déclenchement : `aws budgets execute-budget-action --execution-type RESET_BUDGET_ACTION`.

## Options écartées

| Option | Raison |
|---|---|
| Alertes seules | Personne ne lit ses e-mails la nuit ou le week-end |
| Approbation manuelle | Même problème ; l'automatique est réversible |
| Alarme de coût estimé → SNS → Lambda qui attache la politique | Plus réactif (minutes) mais du code et des droits IAM à maintenir ; à envisager si la latence de Budgets devient un risque |
| Budget filtré sur le service Bedrock | Les modèles tiers apparaissent sous d'autres noms de service (édition « Amazon Bedrock ») : filtre fragile ; le compte est dédié au projet |
| Supprimer ou désactiver la Lambda | Destructif ; Terraform devrait la recréer ; le refus IAM est instantané et réversible |

## Conséquences

- + Dépense Bedrock bornée mécaniquement à ~20 $/mois, sans intervention humaine
- + Action vérifiée `STANDBY` ; rôle protégé sans politique de refus attachée ; « No changes »
- + Gratuit (2 premiers budgets avec action)
- - Données de Budgets mises à jour quelques fois par jour : délai de plusieurs heures (l'alarme de coût estimé, ADR-0053, prévient en minutes)
- - Le budget couvre tout le compte : avec la prod (P7), il passera dans une couche de compte protégeant les deux rôles
- - **Test de déclenchement en attente** : Bedrock est suspendu sur le compte (vérification AWS) ; le test (budget abaissé à 0,01 $) sera fait au rétablissement

## Références

- APPRENTISSAGE.md §42 ; [Budgets Actions](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html)
