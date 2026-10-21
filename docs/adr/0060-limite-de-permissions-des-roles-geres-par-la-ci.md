# ADR-0060 — Limite de permissions des rôles gérés par la CI

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0056) | 2026-10-21 | Production (P7.1a) |

## Contexte

L'audit Well-Architected (P7.0, constat **SEC-F1**, seul constat *High*) a montré que le risque résiduel de l'ADR-0056 était sous-estimé. Le rôle `github-rag-ci-deploy` avait `CreateRole`, `PutRolePolicy`, `UpdateAssumeRolePolicy` et `PassRole` sur `role/rag-*`, **sans limite de permissions**. Du code exécuté sous ce rôle pouvait donc :

- créer un rôle `rag-x` doté d'une politique `*:*` et d'une confiance vers un compte externe : un administrateur dérobé, qui survit à la session OIDC ;
- détacher `rag-dev-deny-bedrock` ou réécrire son contenu, et modifier le budget (`budgets:*` via PowerUserAccess) : le **coupe-circuit désarmé**.

## Décision

Dans le module `github-oidc`, appliqué uniquement par l'administrateur dans la couche `shared` :

- **limite de permissions** `github-rag-ci-workload-boundary` : le plafond de ce que les rôles du projet pourront jamais faire, c'est-à-dire exactement les besoins de la Lambda. Les ressources sont elles aussi restreintes : journaux `/aws/lambda/rag-*`, `bedrock:InvokeModel` sur les profils du compte et les modèles de fondation, `s3vectors:QueryVectors`/`GetVectors` sur `bucket/rag-*`, `ssm:GetParameter` sur `/rag/*/langfuse/*`. Son nom commence par le préfixe de la CI, pas par `rag-` : la CI ne peut ni la modifier, ni la supprimer ;
- **tout ce qui donne des droits** à un rôle (`CreateRole`, `DeleteRole`, `PutRolePolicy`, `DeleteRolePolicy`, `PutRolePermissionsBoundary`, `Attach/DetachRolePolicy`) exige la condition `iam:PermissionsBoundary = github-rag-ci-workload-boundary` ;
- **rôles gérables réduits à `rag-*-api`** (`managed_role_name_patterns`) : ce sont les seuls que la CI déploie, et tous sont couverts par le coupe-circuit. Les autres rôles `rag-*` (action budgétaire) restent à l'administrateur ;
- `iam:PassRole` seulement vers `lambda.amazonaws.com` (`iam:PassedToService`) ;
- **refus explicites** :
  - `iam:DeleteRolePermissionsBoundary` ;
  - détacher, réécrire ou supprimer `rag-*-deny-bedrock` ;
  - `budgets:ModifyBudget` et `budgets:*BudgetAction` ;
- la Lambda reçoit la limite (`permissions_boundary`), par le contrat `/rag/shared/ci/workload-boundary-arn`.

## Options écartées

| Option | Raison |
|---|---|
| Retirer toute gestion IAM de la CI (rôles créés à la main) | Supprime le risque, mais la CI ne couvrirait plus la couche app ; écarté tant que la limite suffit |
| Limite large (tout sauf IAM, Organizations, compte) | Un rôle dérobé garderait presque PowerUserAccess |
| Limite nommée `rag-…` | La CI pourrait la réécrire (`CreatePolicyVersion` sur `policy/rag-*`) |
| Condition sur `UpdateAssumeRolePolicy` | La condition `iam:PermissionsBoundary` ne s'applique pas à cette action ; le risque est borné par la limite et par le coupe-circuit |

## Conséquences

- + **Vérifié par simulation IAM, 17/17 conformes** :
  - refusés : créer un rôle sans limite, créer `rag-evil` même avec la limite, poser `AdministratorAccess` comme limite ou l'attacher, retirer la limite, détacher ou réécrire le coupe-circuit, modifier le budget, `PassRole` vers EC2, modifier son propre rôle, modifier le rôle de l'action budgétaire ;
  - autorisés : créer `rag-prod-api` avec la limite, poser la limite sur `rag-dev-api`, déployer la Lambda, `PassRole` vers Lambda.
- + Un rôle « `*:*` » qui porte la limite ne peut rien d'administratif (IAM, état Terraform, budgets, Lambda : `implicitDeny`).
- + Appels réels de la Lambda (Bedrock génération et embeddings, vecteurs, clés LangFuse) simulés sous la limite : autorisés. Le simulateur refuse tout ARN de flux de journal, même avec `"Resource": "*"` : l'écriture des journaux a donc été vérifiée sur la vraie Lambda après le déploiement.
- + Validé par IAM Access Analyzer et checkov (aucune exception : la limite est restreinte par ressource), ce qui a corrigé une action inexistante (`budgets:DeleteBudget`) et l'absence de condition sur `PassRole`.
- - **Risque résiduel** : la CI peut encore modifier la confiance (`UpdateAssumeRolePolicy`) d'un rôle `rag-*-api`. Un tiers pourrait alors appeler Bedrock à nos frais, borné par le coupe-circuit qui couvre ces rôles, et lire les clés LangFuse. Ce risque est atténué par l'environnement GitHub protégé et la revue des PR.
- - PowerUserAccess reste large hors IAM ; à remplacer par des politiques par service si la CI grandit.

## Références

- docs/audit/2026-10-21 (SEC-F1) ; APPRENTISSAGE.md §51 ; [limites de permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html) ; [re:Post, condition iam:PermissionsBoundary](https://repost.aws/knowledge-center/iam-access-denied-permissions-boundary)
