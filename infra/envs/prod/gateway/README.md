# Couche `prod/gateway`

La Gateway AgentCore (MCP) et son moteur de politiques Cedar en **prod**, sans rôle testeur (module de couche [`layers/gateway`](../../../layers/gateway)).

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |
| <a name="requirement_time"></a> [time](#requirement\_time) | ~> 0.14 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/gateway | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_policy_engine_mode"></a> [policy\_engine\_mode](#input\_policy\_engine\_mode) | Mode du moteur de politiques Cedar : ENFORCE, ou LOG\_ONLY le temps d'un essai (-var policy\_engine\_mode=LOG\_ONLY). | `string` | `"ENFORCE"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_tester_permission_set"></a> [tester\_permission\_set](#input\_tester\_permission\_set) | Jeu de permissions IAM Identity Center autorisé à endosser le rôle testeur de la Gateway. null : pas de testeur. | `string` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Voir le module de couche infra/layers/gateway. |
| <a name="output_gateway_url"></a> [gateway\_url](#output\_gateway\_url) | Voir le module de couche infra/layers/gateway. |
<!-- END_TF_DOCS -->
