# ADR-0035 — Serveur MCP AWS managé, en lecture seule, point d'accès UE

| Statut | Date | Phase |
|---|---|---|
| Accepté, modifié par ADR-0091 (version du proxy) | 2026-10-19 | Production (P0) |

## Contexte

L'assistant de développement (Claude Code) a besoin d'informations AWS **à jour** (documentation Bedrock, S3 Vectors, disponibilité par région). Un serveur `aws-mcp` était déjà configuré globalement, mais en échec (aucun profil AWS), avec un paquet non figé (`@latest`) et le point d'accès américain.

## Décision

Serveur **MCP AWS managé** configuré **au niveau du projet** (`.mcp.json`, versionné) :

```
uvx --python 3.13 mcp-proxy-for-aws-cli@1.7.0 https://aws-mcp.eu-central-1.api.aws/mcp \
    --profile rag-dev --read-only --metadata AWS_REGION=eu-west-3
```

- point d'accès **Francfort** (requêtes dans l'UE) ;
- distribution **`mcp-proxy-for-aws-cli` à version figée** (dépendances transitives figées : protection de la chaîne d'approvisionnement) ;
- **`--read-only`** : documentation, disponibilité régionale, procédures ; l'exécution d'appels d'API est désactivée, toute modification passe par Terraform ;
- **Python 3.13 imposé** à `uvx` (Python 3.15, installé avec l'AWS CLI, n'a pas de *wheel* `pydantic-core`).

L'ancien serveur global, cassé, a été supprimé. Le **MCP Terraform** d'AWS Labs sera ajouté en P2.

## Options écartées

| Option | Raison |
|---|---|
| Garder le serveur global (`@latest`, us-east-1) | En échec ; version non figée ; hors UE |
| Mode lecture-écriture | Modifications hors Terraform, non tracées ; moindre privilège non respecté |
| Recherche web seule | Informations parfois périmées (cf. versions de proxy contradictoires) |

## Conséquences

- + Documentation AWS officielle et à jour dans la session ; configuration reproductible pour tout contributeur
- - Nécessite une session SSO valide (`aws sso login --profile rag-dev`) et l'approbation du serveur au démarrage de Claude Code
- - Version du proxy à mettre à jour manuellement

## Références

- APPRENTISSAGE.md §21
- [mcp-proxy-for-aws-cli (PyPI)](https://pypi.org/project/mcp-proxy-for-aws-cli/)
