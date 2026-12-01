# bff

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_archive"></a> [archive](#requirement\_archive) | >= 2.8 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_agent"></a> [agent](#module\_agent) | ../../modules/contract-read | n/a |
| <a name="module_bff"></a> [bff](#module\_bff) | ../../modules/bff | n/a |
| <a name="module_ci"></a> [ci](#module\_ci) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_guardrail"></a> [guardrail](#module\_guardrail) | ../../modules/prompt-guardrail | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_guardrail_mode"></a> [guardrail\_mode](#input\_guardrail\_mode) | detect : signaler sans bloquer (mesure des faux positifs) ; block : refuser la question (400). | `string` | `"detect"` | no |
| <a name="input_guardrail_strength"></a> [guardrail\_strength](#input\_guardrail\_strength) | Sensibilité du filtre : LOW, MEDIUM ou HIGH. | `string` | `"HIGH"` | no |
| <a name="input_guardrail_tier"></a> [guardrail\_tier](#input\_guardrail\_tier) | Niveau du guardrail que le BFF applique à la question ; null : pas de filtre. | `string` | `null` | no |
| <a name="input_guardrail_tiers"></a> [guardrail\_tiers](#input\_guardrail\_tiers) | Niveaux de guardrail à créer (CLASSIC, STANDARD) : les deux pour les comparer, un seul ensuite. | `list(string)` | `[]` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées du BFF (questions traitées en même temps) ; null : pas de réservation. | `number` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_function_url"></a> [function\_url](#output\_function\_url) | Function URL du BFF (AWS\_IAM : seul un appel signé passe). |
<!-- END_TF_DOCS -->
