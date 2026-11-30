# ADR-0091 — Serveurs MCP à jour, et la documentation LangChain en MCP

| Statut | Date | Phase |
|---|---|---|
| Accepté (modifie ADR-0035, ADR-0040) | 2026-11-30 | Reconstruction |

## Contexte

Les deux serveurs MCP du projet sont figés (ADR-0035, ADR-0040) et se mettent à jour à la main. Au 2026-11-30 :

| Serveur | Figé | Dernière version |
|---|---|---|
| `mcp-proxy-for-aws-cli` | 1.7.0 | 2.0.0 (2026-11-18) |
| `terraform-mcp-server` (HashiCorp) | 1.3.0 | 1.4.1 (2026-10-23) |

Le proxy AWS 1.8.0 impose HTTPS pour la signature SigV4, transmet les capacités du client au serveur distant et, en lecture seule, signale un outil introuvable au lieu d'un faux refus. La 2.0.0 passe à fastmcp 4 et au SDK MCP Python v2, sans changer la ligne de commande.

Par ailleurs, le cœur applicatif repose sur LangChain et LangGraph, dont la documentation change vite. Elle n'avait pas de source officielle dans la session : seulement la recherche web ou la mémoire de l'assistant, avec le risque d'API périmées que l'ADR-0035 écartait déjà pour AWS.

## Décision

1. **Proxy AWS en 2.0.0** : `mcp-proxy-for-aws-cli@2.0.0`. Les autres réglages ne changent pas (point d'accès UE, `rag-dev`, `--read-only`, Python 3.13).
2. **MCP Terraform en 1.4.1** : binaire téléchargé depuis releases.hashicorp.com, empreinte SHA-256 vérifiée (`darwin_arm64` : `10e6d49e8437b4099d2d4435d87b95c6896a98ec4ba140bdaa48d0aaadc17f1b`). Il est installé au même chemin (`~/.local/bin`) avec les mêmes réglages (`--toolsets registry`, `ENABLE_TF_OPERATIONS=false`).
3. **Documentation LangChain en MCP** : le serveur officiel `https://docs.langchain.com/mcp` (HTTP, sans authentification), déclaré dans `.mcp.json` sous le nom `langchain-docs`.
4. **Lecture seule côté LangChain aussi** : son outil `submit_feedback` envoie des données à LangChain. Il est refusé dans `.claude/settings.json` (`permissions.deny`), si bien qu'il ne reste que les deux outils de recherche.

Ces trois serveurs ont été vérifiés par une requête MCP `initialize` puis `tools/list` :

| Serveur | Outils |
|---|---|
| `aws-mcp` 2.0.0 | 6 outils, les mêmes qu'en 1.7.0 |
| `terraform` 1.4.1 | 9 outils ; `search_providers` est remplacé par `search_provider_docs` |
| `langchain-docs` | `search_docs_by_lang_chain`, `query_docs_filesystem_docs_by_lang_chain` (lecture), `submit_feedback` (refusé) |

## Options écartées

| Option | Raison |
|---|---|
| Proxy AWS en 1.8.0 seulement | Il apporte les mêmes correctifs de sécurité, mais reste sur le SDK MCP Python v1, que la 2.0.0 remplace ; la ligne de commande est identique et la 2.0.0 démarre |
| MCP AgentCore et AWS Knowledge (AWS Labs) | Leur contenu est déjà couvert par `aws-mcp` et par le skill `amazon-bedrock` |
| Context7 (documentation de bibliothèques) | Service tiers et générique, alors que LangChain publie sa propre documentation en MCP |
| MCP GitHub | `gh` suffit et marche déjà |

## Conséquences

- + Documentation officielle et à jour pour les trois piliers du projet : AWS, Terraform et LangChain/LangGraph
- + Correctifs du proxy AWS (HTTPS imposé pour SigV4)
- - Un serveur HTTP distant **ne se fige pas** : la version de `langchain-docs` dépend de LangChain. Ce risque est acceptable, car il ne fournit que de la documentation, sans rien exécuter en local
- - Les requêtes de documentation partent chez LangChain (sujets techniques, pas de données du projet)
- - Le binaire Terraform reste installé à la main, avec vérification de l'empreinte seulement (pas de signature GPG : `gpg` n'est pas installé)

## Références

- APPRENTISSAGE.md §21 et §26
- [mcp-proxy-for-aws : notes de version](https://github.com/aws/mcp-proxy-for-aws/releases)
- [terraform-mcp-server (releases.hashicorp.com)](https://releases.hashicorp.com/terraform-mcp-server/)
- [LangChain : documentation en MCP](https://docs.langchain.com/mcp)
