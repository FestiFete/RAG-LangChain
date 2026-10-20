# ADR-0056 — CI : GitHub Actions par OIDC, deux rôles (plan et déploiement)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0029) | 2026-10-20 | Production (P6.1) |

## Contexte

La CI/CD (ADR-0029) doit exécuter `terraform plan` sur les pull requests et déployer en dev (puis en prod), sans clé d'accès AWS stockée dans GitHub. Le dépôt `FestiFete/RAG-LangChain` est **privé**. La session SSO locale (4 h) ne convient pas aux tâches automatisées (constat de P5 : une surveillance de nuit a perdu ses identifiants).

## Décision

Module `infra/modules/github-oidc`, appelé par la couche `infra/shared` (le fournisseur OIDC est un objet du compte) ; contrat `/rag/shared/ci/{plan-role-arn,deploy-role-arn}` :

- **fournisseur OIDC** `token.actions.githubusercontent.com`, audience `sts.amazonaws.com`, sans empreinte (AWS valide le certificat de GitHub) ;
- **`github-rag-ci-plan`** : endossable si `sub = repo:FestiFete/RAG-LangChain:pull_request` ; `ReadOnlyAccess` + **refus explicite** de `ssm:GetParameter*` sur `/rag/*/langfuse/*` (ReadOnlyAccess permettrait de lire les SecureString) ;
- **`github-rag-ci-deploy`** : endossable si `sub = repo:FestiFete/RAG-LangChain:environment:dev` (environnement GitHub **protégé**) ; `PowerUserAccess` (tout sauf IAM, Organizations, compte) + IAM limité aux rôles et politiques `rag-*` ; `AttachRolePolicy` seulement pour des politiques `rag-*` (jamais une politique AWS comme `AdministratorAccess`) ;
- préfixe des rôles de la CI (`github-rag-ci-`) **distinct** de celui du projet (`rag-`) : le déployeur ne peut pas modifier ses propres droits ;
- sessions d'**1 heure** au plus.

## Options écartées

| Option | Raison |
|---|---|
| Clés d'accès d'un utilisateur IAM en secret GitHub | Secret longue durée, à faire tourner, exploitable s'il fuit |
| Un seul rôle pour PR et déploiement | Une PR (code non revu) pourrait modifier l'infrastructure |
| Confiance sur la branche (`ref:refs/heads/develop`) | Les environnements GitHub ajoutent des règles de protection (relecteurs, branches autorisées) |
| `AdministratorAccess` pour le déployeur | Peut tout faire, y compris modifier sa propre confiance |
| Limites de permissions (*permissions boundaries*) dès maintenant | Parade complète au risque résiduel, mais complexité ; examinée à l'audit (P7) |

## Conséquences

- + Aucune clé AWS dans GitHub ; identifiants neufs et courts à chaque exécution
- + Vérifié par simulation IAM : plan → lecture de la clé LangFuse `explicitDeny`, modification de la Lambda refusée ; déployeur → `AdministratorAccess` sur `rag-dev-api` refusé, modification de son propre rôle refusée, Lambda et ECR autorisés ; checkov 57/57
- - **Risque résiduel** : le déployeur peut écrire une politique **en ligne** sur un rôle `rag-*` (simulation : `allowed`) ; atténué par l'environnement GitHub protégé et la revue des plans ; à traiter par des limites de permissions (P7)
- - La couche `shared` (OIDC, ECR) reste appliquée à la main (administrateur) : la CI ne peut pas modifier ses propres accès

## Références

- APPRENTISSAGE.md §45 ; [OIDC GitHub Actions avec AWS](https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services) ; [`aws-actions/configure-aws-credentials`](https://github.com/aws-actions/configure-aws-credentials)
