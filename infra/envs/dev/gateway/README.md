# Couche `dev/gateway`

La **Gateway AgentCore** (MCP) de l'environnement **dev** (module [`agentcore-gateway`](../../../modules/agentcore-gateway/README.md)) :
elle expose en outils MCP la Lambda publiée par `dev/tools` (`/rag/dev/tools/*`). Entrée **SigV4** (`AWS_IAM`),
fermée par une politique de ressource (ADR-0075) : seuls le futur rôle `rag-dev-runtime` (P8.5) et le rôle testeur
`rag-dev-gateway-tester` peuvent l'appeler, **pas l'administrateur en direct** (403). Chaque appel d'outil passe
ensuite par un moteur de politiques Cedar (ADR-0076, [`policies/`](../../../layers/gateway/policies/)) : `get_article`
seulement pour les 108 articles de l'index. Publie son contrat pour le Runtime : `/rag/dev/gateway/*`. Aucun coût au
repos ; 0,000025 $ par décision Cedar.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/gateway init
terraform -chdir=infra/envs/dev/gateway plan -out=gateway.tfplan
uv run python scripts/call_gateway.py dev tools/list --as tester
```

Essayer une politique sans l'imposer : `terraform -chdir=infra/envs/dev/gateway apply -var policy_engine_mode=LOG_ONLY`.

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
