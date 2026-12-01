# ADR-0040 — Outillage IaC : pre-commit, tflint, checkov, gitleaks et MCP Terraform de HashiCorp

| Statut | Date | Phase |
|---|---|---|
| Accepté, modifié par ADR-0091 (version du MCP Terraform) | 2026-10-19 | Production (P2.1) |

## Contexte

ADR-0027 prévoit des contrôles automatiques (format, validation, lint, sécurité, documentation) pour une infrastructure Terraform industrialisable. L'assistant de développement a aussi besoin d'une documentation **à jour** du fournisseur AWS (S3 Vectors est un service récent).

## Décision

**Outils locaux** (Homebrew, versions constatées) : tflint 0.64.0 (tap officiel `terraform-linters/tap`, retiré du catalogue principal de Homebrew), terraform-docs 0.24.0, pre-commit 4.7.0, checkov 3.3.20.

**`.pre-commit-config.yaml`** (versions de hooks figées) : hygiène des fichiers, **gitleaks** (secrets), détection de clés privées, `terraform_fmt`, `terraform_validate`, `terraform_tflint`, `terraform_docs`, `terraform_checkov`, et les tests `pytest` du paquet. Les mêmes contrôles seront rejoués en CI (P6).

**`.tflint.hcl`** : préréglage `recommended` + jeu de règles **AWS 0.49.0** (figé).

**MCP Terraform** : le serveur officiel de **HashiCorp** (`terraform-mcp-server` 1.3.0, binaire téléchargé depuis releases.hashicorp.com, **empreinte SHA-256 vérifiée**), limité au jeu d'outils `registry` (documentation des fournisseurs, modules et politiques), opérations désactivées (`ENABLE_TF_OPERATIONS=false`).

## Options écartées

| Option | Raison |
|---|---|
| `awslabs.terraform-mcp-server` | Paquet **retiré** de PyPI (« superseded by hashicorp/terraform-mcp-server »), tous ses outils marqués *deprecated* ; de plus, il ne figeait pas sa dépendance `mcp` et plantait avec `mcp` 2.x |
| Image Docker du MCP HashiCorp | Docker Desktop reste fermé (mémoire du poste, cf. §11) |
| Opérations Terraform via le MCP | Les changements passent par `terraform plan/apply` explicites, puis par la CI |

## Conséquences

- + Chaque commit est contrôlé (secrets, format, sécurité, tests) ; documentation des modules générée automatiquement
- + Documentation Terraform à jour dans la session, en lecture seule
- - Mises à jour manuelles des versions figées (`pre-commit autoupdate`, binaire MCP)

## Références

- APPRENTISSAGE.md §26
