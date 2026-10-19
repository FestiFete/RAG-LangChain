# Configuration de tflint : règles génériques Terraform + règles propres à AWS (versions figées).
config {
  call_module_type = "local" # analyse aussi les modules locaux (infra/modules)
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}

plugin "aws" {
  enabled = true
  version = "0.49.0"
  source  = "github.com/terraform-linters/tflint-ruleset-aws"
}
