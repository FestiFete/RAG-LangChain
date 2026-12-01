# Module `github-oidc`

Authentification de **GitHub Actions** auprès d'AWS **sans clé stockée** (ADR-0029, ADR-0056) : GitHub signe
un jeton OIDC décrivant l'exécution ; AWS STS le troque contre des identifiants temporaires (1 h au plus) si
les conditions de confiance correspondent.

| Rôle | Endossable par (`sub` du jeton) | Droits |
|---|---|---|
| `<prefix>-plan` | `repo:<propriétaire>@<id>/<nom>@<id>:pull_request` | `ReadOnlyAccess`, sauf les secrets (`protected_parameter_paths`) |
| `<prefix>-deploy` | `repo:<propriétaire>@<id>/<nom>@<id>:environment:<env>` (environnements GitHub protégés) | `PowerUserAccess` + IAM limité aux rôles et politiques `<managed_resource_prefix>*` |

Le préfixe des rôles de la CI (`github-rag-ci`) diffère de celui du projet (`rag-`) : le rôle déployeur ne peut
pas modifier ses propres droits.

Le `sub` est le **sujet immuable** de GitHub (ADR-0057) : il contient les identifiants numériques du propriétaire
et du dépôt (`gh api repos/<propriétaire>/<nom>/actions/oidc/customization/sub` donne le préfixe). Dans un workflow :

```yaml
permissions:
  id-token: write   # autorise GitHub à émettre le jeton OIDC
  contents: read
steps:
  - uses: aws-actions/configure-aws-credentials@v4
    with:
      role-to-assume: arn:aws:iam::<compte>:role/github-rag-ci-plan
      aws-region: eu-west-3
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_iam_openid_connect_provider.github](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_openid_connect_provider) | resource |
| [aws_iam_policy.workload_boundary](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_policy) | resource |
| [aws_iam_role.deploy](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role.plan](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.deploy_iam](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_iam_role_policy.plan_deny_content](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_iam_role_policy.plan_deny_secrets](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_iam_role_policy.plan_read_recent_services](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_iam_role_policy_attachment.deploy_power_user](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy_attachment) | resource |
| [aws_iam_role_policy_attachment.plan_read_only](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy_attachment) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.deploy_iam](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.plan_deny_content](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.plan_deny_secrets](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.plan_read_recent_services](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.trust](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_partition.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/partition) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_content_bucket_patterns"></a> [content\_bucket\_patterns](#input\_content\_bucket\_patterns) | Buckets dont les objets peuvent contenir des conversations (piste CloudTrail) : le rôle de plan ne peut pas les lire. | `list(string)` | `[]` | no |
| <a name="input_content_log_group_patterns"></a> [content\_log\_group\_patterns](#input\_content\_log\_group\_patterns) | Groupes de journaux qui contiennent des conversations (traces, journaux de l'agent) : le rôle de plan ne peut pas les lire. Liste vide : pas de refus. | `list(string)` | `[]` | no |
| <a name="input_deploy_environments"></a> [deploy\_environments](#input\_deploy\_environments) | Environnements GitHub (protégés) autorisés à endosser le rôle déployeur. | `list(string)` | <pre>[<br/>  "dev"<br/>]</pre> | no |
| <a name="input_github_repository"></a> [github\_repository](#input\_github\_repository) | Dépôt GitHub autorisé, « propriétaire/nom » (les jetons des autres dépôts sont refusés). | `string` | n/a | yes |
| <a name="input_github_repository_ids"></a> [github\_repository\_ids](#input\_github\_repository\_ids) | Identifiants numériques du propriétaire et du dépôt (gh api repos/<propriétaire>/<nom> --jq '.owner.id, .id'), présents dans le sujet immuable du jeton. | <pre>object({<br/>    owner      = number<br/>    repository = number<br/>  })</pre> | n/a | yes |
| <a name="input_managed_resource_prefix"></a> [managed\_resource\_prefix](#input\_managed\_resource\_prefix) | Préfixe des rôles et politiques IAM que le rôle déployeur peut gérer (ceux du projet). | `string` | `"rag-"` | no |
| <a name="input_managed_role_name_patterns"></a> [managed\_role\_name\_patterns](#input\_managed\_role\_name\_patterns) | Motifs des noms de rôles que la CI peut créer et modifier (null : <managed\_resource\_prefix>*). À restreindre aux rôles couverts par le coupe-circuit. | `list(string)` | `null` | no |
| <a name="input_max_session_seconds"></a> [max\_session\_seconds](#input\_max\_session\_seconds) | Durée maximale d'une session de la CI. | `number` | `3600` | no |
| <a name="input_name_prefix"></a> [name\_prefix](#input\_name\_prefix) | Préfixe des rôles de la CI. Différent du préfixe des ressources (rag-) : le rôle déployeur ne peut pas modifier ses propres droits. | `string` | `"github-rag-ci"` | no |
| <a name="input_pass_role_services"></a> [pass\_role\_services](#input\_pass\_role\_services) | Services auxquels la CI peut confier un rôle du projet (iam:PassedToService). | `list(string)` | <pre>[<br/>  "lambda.amazonaws.com"<br/>]</pre> | no |
| <a name="input_protected_parameter_paths"></a> [protected\_parameter\_paths](#input\_protected\_parameter\_paths) | Chemins SSM (secrets) que le rôle de plan ne doit jamais lire, ex. /rag/*/langfuse/*. | `list(string)` | `[]` | no |
| <a name="input_protected_policy_arn_patterns"></a> [protected\_policy\_arn\_patterns](#input\_protected\_policy\_arn\_patterns) | Politiques que la CI ne doit jamais détacher ni réécrire (coupe-circuit budgétaire), motifs d'ARN. | `list(string)` | `[]` | no |
| <a name="input_workload_boundary_policy_json"></a> [workload\_boundary\_policy\_json](#input\_workload\_boundary\_policy\_json) | Limite de permissions (document JSON) imposée à tout rôle du projet créé ou modifié par la CI : le plafond de ce que ces rôles pourront jamais faire. | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_deploy_role_arn"></a> [deploy\_role\_arn](#output\_deploy\_role\_arn) | Rôle de déploiement (environnements protégés) : à mettre dans le workflow. |
| <a name="output_plan_role_arn"></a> [plan\_role\_arn](#output\_plan\_role\_arn) | Rôle des pull requests (terraform plan, lecture seule) : à mettre dans le workflow. |
| <a name="output_provider_arn"></a> [provider\_arn](#output\_provider\_arn) | Fournisseur OIDC de GitHub Actions. |
| <a name="output_workload_boundary_arn"></a> [workload\_boundary\_arn](#output\_workload\_boundary\_arn) | Limite de permissions à poser sur chaque rôle du projet (permissions\_boundary). |
<!-- END_TF_DOCS -->
