# ADR-0074 — Une Gateway AgentCore (MCP, SigV4) devant la Lambda d'outils

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0072) | 2026-10-22 | Migration AgentCore (P8.2) |

## Contexte

Depuis P8.1 (ADR-0072), les outils vivent dans la Lambda `rag-<env>-tools`, au format d'une cible de Gateway. Le futur agent sur AgentCore Runtime (P8.5) doit les appeler **sans connaître ni la Lambda, ni S3 Vectors** : par MCP, le protocole standard des outils d'agents. La Gateway fait la traduction : MCP (JSON-RPC sur HTTPS) d'un côté, `lambda:Invoke` de l'autre.

## Décision

- **Une Gateway MCP par environnement**, `rag-<env>-gateway`, avec **une cible** `constitution` vers la Lambda d'outils. Le LLM voit `constitution___get_article` et `constitution___search_constitution`.
- **Entrée `AWS_IAM` (SigV4)** : chaque requête est signée par une identité IAM du compte, qui doit avoir `bedrock-agentcore:InvokeGateway` sur cette Gateway. Pas de fournisseur de jetons (Cognito, OAuth) à exploiter : l'appelant sera un rôle AWS (le Runtime). Restreindre l'entrée au **seul** rôle du Runtime est l'objet de P8.3.
- **Sortie `GATEWAY_IAM_ROLE`** : le rôle `rag-<env>-gateway` ne peut que `lambda:InvokeFunction` sur **cette** Lambda. Sa confiance exige `aws:SourceAccount` et `aws:SourceArn` = `gateway/rag-<env>-gateway-*` (*confused deputy*) ; sa limite de permissions est celle de la CI, qui gagne `InvokeProjectTools` (fonctions `rag-*-tools` seulement). Aucune politique de ressource sur la Lambda : l'appel se fait dans le même compte, la politique d'identité suffit.
- **Une seule description des outils** : `src/rag_tools/tool_schemas.json`. Terraform la lit pour la cible (`jsondecode`), et les tests Python vérifient qu'elle correspond aux arguments du gestionnaire. Changer une description, c'est changer un fichier, vu par les deux.
- **Pas de recherche sémantique des outils** (`search_type`) : 2 outils, le LLM les voit tous ; **pas de `exception_level = DEBUG`** : le détail des erreurs ne part pas vers l'appelant ; **pas de clé KMS propre** : la Gateway ne stocke que sa configuration.
- **Nouvelle couche `gateway`** (`infra/layers/gateway`, `infra/envs/dev/gateway`), contrat `/rag/<env>/gateway/{gateway-id,gateway-arn,gateway-url,role-name}` ; plan dans la CI ; première application **à la main**, comme `tools`.
- **`scripts/call_gateway.py`** : un client MCP minimal (bibliothèque standard et botocore) qui signe en SigV4 et enchaîne `initialize`, `tools/list`, `tools/call`.

## Options écartées

| Option | Raison |
|---|---|
| Entrée JWT (Cognito) | Un pool d'utilisateurs, des clients et des secrets à gérer, pour un appelant qui est un rôle AWS |
| Entrée `NONE` | N'importe qui sur Internet pourrait appeler les outils, donc Bedrock et S3 Vectors à nos frais |
| Schéma des outils écrit dans Terraform | Deux descriptions à tenir à jour : celle que voit le LLM dériverait de celle que teste la Lambda |
| Cible OpenAPI ou serveur MCP | Il faudrait une API HTTP devant la Lambda ; la cible Lambda appelle directement la fonction |
| Politique de ressource sur la Lambda pour la Gateway | Inutile dans le même compte ; une politique de plus à auditer |

## Conséquences

- + Les outils sont **découvrables** (`tools/list`) et appelables par n'importe quel client MCP autorisé, pas seulement notre agent.
- + Aucun coût au repos : 0,005 $ pour 1 000 appels (`tools/list` et `tools/call`), soit environ 0,000015 $ par question à 2 outils.
- + `get_article` reste vérifiable **sans Bedrock**, de bout en bout : client signé → Gateway → Lambda → S3 Vectors.
- − Tout principal du compte avec `InvokeGateway` peut appeler la Gateway, y compris l'administrateur : à restreindre au rôle du Runtime (P8.3). **Fait** : ADR-0075.
- − IAM est à cohérence différée : créer la cible juste après le rôle échoue (constaté). Le module attend 20 s (`time_sleep`, fournisseur `hashicorp/time`) entre les deux.
- + Une exception de la Lambda arrive à l'appelant comme « An internal error occurred » (`isError: true`) : aucun détail interne ne fuit.
- − Un saut de plus par appel d'outil (Gateway → Lambda) : la latence sera mesurée en P8.5.
- − Le rôle `rag-*-gateway` n'est pas encore géré par la CI, qui ne gère que `rag-*-api` (P8.11).
