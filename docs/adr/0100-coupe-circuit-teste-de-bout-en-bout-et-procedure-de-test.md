# ADR-0100 — Coupe-circuit testé de bout en bout, et procédure de test

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0054, ADR-0093) | 2026-12-01 | Reconstruction (C1d) |

## Contexte

Le coupe-circuit budgétaire (ADR-0054, étendu au BFF par ADR-0093) est une action AWS Budgets `APPLY_IAM_POLICY`. Au-delà du budget, elle attache `rag-account-deny-bedrock` aux rôles protégés. Il n'avait jamais été déclenché de bout en bout sur AgentCore.

Le test a été mené le 2026-12-01 sur la dev seule, au choix de l'utilisateur : la prod ne devait pas être coupée.

**Constat 1 : aucun déclenchement sans dépense visible.**
- À 11:21, budget à 0,01 $ : rien ne se passe pendant 7 heures.
- La dépense de décembre n'apparaît qu'en fin d'après-midi : Cost Explorer affiche 2,20 $ vers 18:00, Budgets se recalcule à 17:11.

**Constat 2 : l'évaluation est immédiate.** À 18:13, le budget est abaissé à 1 $, sous une dépense déjà connue (2,20 $). Budgets réévalue **au moment même de la modification** et exécute l'action (`EXECUTION_SUCCESS`). Il n'attend pas son prochain recalcul.

**Constat 3 : la prod a été coupée par erreur.** La même application de `account` changeait aussi la liste des rôles (`environments = ["dev"]`). Terraform a mis à jour le budget **avant** l'action. L'action s'est donc exécutée avec l'**ancienne** liste, dev et prod, et la prod a répondu 503 de 18:13 à 18:18.

**Constat 4 : une action modifiée pendant son exécution laisse des rôles attachés.** Retirer des rôles d'une action exécutée la remet en `STANDBY`, mais **sans détacher** la politique des rôles retirés. `RESET_BUDGET_ACTION` est alors refusé (`ResourceLockedException … ActionStatus: Standby`). Les rôles de prod ont dû être détachés à la main (`aws iam detach-role-policy`, lancé par l'utilisateur).

**Le mécanisme, lui, est prouvé :**
- la politique est attachée aux 6 rôles ;
- les deux pages répondent **503 « Le service est en pause. Réessayez plus tard. » avec `Retry-After: 3600`** (ADR-0093) ;
- après la remise en état, les deux pages répondent 200 ;
- simulateur IAM 36/36, plan `account` à « No changes ».

## Décision

**Procédure de test du coupe-circuit** :
1. **Une application = un seul changement.** Ne jamais modifier dans la même application de `account` le budget et la liste des rôles protégés (`environments`, `bedrock_components`, `runtime_caller_components`).
2. Pour ne tester qu'un environnement :
   - d'abord retirer l'autre de la liste, dans une application dont le budget ne change pas, en vérifiant que l'action reste `STANDBY` ;
   - **ensuite seulement**, abaisser le budget sous la dépense **déjà visible** dans Budgets (`CalculatedSpend.ActualSpend`).
3. Vérifier : statut `EXECUTION_SUCCESS`, politique attachée aux seuls rôles visés, 503 « en pause » sur la page visée, 200 sur l'autre.
4. Remise en état :
   - budget à 20 $ **d'abord** ;
   - puis `RESET_BUDGET_ACTION` (`terraform output reset_command`), qui n'est possible que si la définition de l'action n'a **pas** changé entre-temps ;
   - **enfin**, rétablir la liste des rôles.
5. Contrôle : aucune politique d'interdiction attachée, simulateur IAM, plan `account` sans changement, une vraie question sur chaque page.

Si un rôle reste attaché alors que l'action est `STANDBY`, le seul remède est de le détacher à la main (`aws iam detach-role-policy`).

## Options écartées

| Option | Raison |
|---|---|
| Tester dev et prod ensemble | Refusé par l'utilisateur : la prod ne doit pas être coupée pour un test |
| Abaisser le budget sous une dépense pas encore visible | Rien ne se déclenche tant que Cost Explorer et Budgets n'ont pas la dépense (environ 7 h constatées) |
| Faire porter la liste des rôles par une variable distincte de CloudTrail | Utile, mais ce n'est pas ce qui a causé l'incident ; à reprendre si la procédure ne suffit pas |

## Conséquences

- \+ Le coupe-circuit est **prouvé de bout en bout** sur AgentCore : un dépassement coupe Bedrock, le Runtime et le filtre, et le visiteur reçoit un 503 propre.
- \+ La procédure évite la coupure involontaire d'un environnement.
- \- Un test reste délicat. Budgets agit instantanément, et une action modifiée en cours d'exécution oblige à détacher à la main.
- \- Pendant un test qui retire la prod de la liste, la piste CloudTrail n'enregistre plus les appels AgentCore des rôles de prod (même variable `environments`).

## Références

- ADR-0054 (coupe-circuit), ADR-0093 (étendu au BFF, 503 « en pause »), ADR-0097 (`account` toujours sur demande)
- [Configuring a budget action](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html)
