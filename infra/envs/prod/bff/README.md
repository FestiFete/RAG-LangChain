# Couche `prod/bff`

Le BFF (Lambda mince entre CloudFront et l'agent) en **prod** (module de couche [`layers/bff`](../../../layers/bff)), avec le filtre d'attaques de prompt (ADR-0096).

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_archive"></a> [archive](#requirement\_archive) | ~> 2.8 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/bff | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_guardrail_mode"></a> [guardrail\_mode](#input\_guardrail\_mode) | detect : signaler sans bloquer (mesure des faux positifs) ; block : refuser la question (400). | `string` | `"detect"` | no |
| <a name="input_guardrail_strength"></a> [guardrail\_strength](#input\_guardrail\_strength) | Sensibilité du filtre : LOW, MEDIUM ou HIGH. | `string` | `"HIGH"` | no |
| <a name="input_guardrail_tier"></a> [guardrail\_tier](#input\_guardrail\_tier) | Niveau du guardrail que le BFF applique à la question ; null : pas de filtre. | `string` | `null` | no |
| <a name="input_guardrail_tiers"></a> [guardrail\_tiers](#input\_guardrail\_tiers) | Niveaux de guardrail à créer (CLASSIC, STANDARD) : les deux pour les comparer, un seul ensuite. | `list(string)` | `[]` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées du BFF (questions traitées en même temps). | `number` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Voir le module de couche infra/layers/bff. |
| <a name="output_function_url"></a> [function\_url](#output\_function\_url) | Voir le module de couche infra/layers/bff. |
<!-- END_TF_DOCS -->
