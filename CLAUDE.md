# CLAUDE.md — consignes pour les agents de code

RAG pédagogique sur la Constitution de 1958 : un laboratoire (V1–V4) et une production sur Amazon Bedrock AgentCore.
Ce fichier donne les **règles qui ne se lisent pas dans le code**. Le « pourquoi » de chaque règle est dans son ADR
(`docs/adr/`) : lire l'ADR avant de contourner une règle, écrire un ADR pour en changer une (ADR-0097).

## Le dépôt en trois mondes
| Où | Quoi | Règle |
|---|---|---|
| `*.py` à la racine, `*.json` de jeux de questions | Laboratoire V1–V4, évaluations, comparaisons | Peut tout importer (groupe `lab`). |
| `src/rag_app/` | Agent (LangGraph), servi par AgentCore Runtime (image `Dockerfile.runtime`) | Dépendances de **production** seulement (ADR-0045, 0079). |
| `src/rag_tools/` | Lambda d'outils (zip, **sans LangChain**) derrière la Gateway (ADR-0072) | Bibliothèque standard + boto3. |
| `src/rag_bff/` | BFF (Lambda zip), seul appelant du Runtime (ADR-0082) | Idem. |
| `infra/` | Terraform : `bootstrap`, `account`, `shared`, puis `envs/<env>/<couche>` → `layers/` → `modules/` | Voir « Terraform ». |
| `web/` | Page statique servie par CloudFront (ADR-0049) | Rendu sans HTML injecté. |

## Commandes
```bash
uv sync                                   # tout l'environnement local (groupes dev, local, lab, runtime)
uv run ruff check .                       # lint Python (ADR-0097)
uv run pytest -q                          # tests unitaires, sans AWS
uvx pre-commit@4.7.0 run --all-files      # tout ce que la CI contrôle (fmt, tflint, checkov, gitleaks, pytest…)
```
Contre la dev (identité `AWS_PROFILE=rag-dev`, session SSO) : `scripts/call_bff.py`, `scripts/invoke_runtime.py`,
`scripts/call_tool.py`, `scripts/call_gateway.py`, puis les garde-fous :
`scripts/evaluate_agentcore.py dev --gate`, `scripts/evaluate_adversarial.py dev --gate`,
`scripts/evaluate_retrieval.py dev`, `scripts/simulate_iam.py`.

## Invariants (ne pas casser sans nouvel ADR)
1. **Aucun contenu dans les journaux** : ni question, ni réponse, ni arguments d'outil (ADR-0052, 0085).
   Test : `tests/test_service.py`. Les traces de prod masquent le contenu.
2. **Le Runtime répond toujours 200** avec une enveloppe `{status, error, retry_after}` ; le BFF la traduit en
   200/400/503/500 (ADR-0081, 0064). Un 4xx/5xx du conteneur deviendrait un 424 sans corps.
3. **Un saut = une identité = un contrôle** : BFF → Runtime (politique de ressource), Runtime → Gateway (politique
   de ressource + Cedar en ENFORCE), Gateway → Lambda d'outils (ADR-0075, 0076, 0082). Ajouter un appelant touche
   les trois. Seule exception : en **dev**, le rôle de déploiement de la CI appelle aussi le Runtime, pour évaluer
   la version candidate (endpoint DEFAULT) avant de basculer `live` (ADR-0098).
4. **Terraform possède les ressources** : le code ne crée jamais d'index, de bucket ni de rôle
   (`create_index_if_not_exist=False`).
5. **Modèles** : Claude Haiku 4.5 et Cohere Embed v4 par profils d'inférence d'application étiquetés
   (ADR-0038, 0037, 0094). Ne pas changer de modèle sans mesure (jeu de référence + juge).
6. **Une erreur d'outil n'est pas un refus** : Cedar refuse en HTTP 200 + JSON-RPC `-32002` (rendu au LLM) ;
   une panne d'outil (`isError`) devient un 503 (`src/rag_app/gateway.py`).

## Terraform
- Une couche = un état. Les couches échangent par **contrats SSM** `/rag/<env>/<couche>/*`, jamais par
  `terraform_remote_state` (ADR-0027, 0063) ; `scripts/check_layer_identity.py` vérifie clé d'état et environnement
  (ADR-0062).
- Ordre : `bootstrap` → `account` → `shared` → par environnement `data` → `tools` → `gateway` → `agent` → `bff`
  → `edge` → `observability` (`scripts/env.sh`, ADR-0068). Destruction dans l'ordre inverse ; `data` n'est jamais
  détruite par `env.sh` (`prevent_destroy`).
- Appliquer une couche : `scripts/apply-layer.sh envs/dev/<couche>` (plan enregistré, puis CE plan).

## Autonomie (périmètre accordé à l'agent)
- **Sans demander** : branches, commits, PR, merge de ses propres PR quand la CI est verte, `apply` des couches
  **dev**, scripts de mesure contre la dev.
- **Toujours demander** : tout ce qui touche la **prod**, `account`, `shared` ou `bootstrap` ; toute destruction
  (`destroy`, `env.sh down`, `everything.sh`, suppression de données, `terraform state rm`) ; toute réécriture
  forcée de `develop`/`main`. Le hook `.claude/hooks/guard_bash.py` impose cette confirmation (ADR-0097).
- Le budget du compte : ne jamais laisser le coupe-circuit dans un état de test (ADR-0054, 0093).

## Façon de travailler
- En français : code commenté, commits, PR, ADR.
- Une brique par PR, branche depuis `develop`. Titre de commit : `<phase> — <quoi> (ADR-NNNN)`, ex.
  `C2 — Filtre d'attaques de prompt, jeu adversarial (ADR-0096)`. Corps de PR : **Pourquoi / Quoi / Mesures /
  Déjà appliqué en dev / Pas encore appliqué**.
- Une décision structurante → un ADR dans la même PR (compétence `nouvel-adr`). Un outil de l'agent → la
  compétence `ajouter-un-outil`.
- Mesurer avant d'affirmer : un chiffre, sa date, la commande qui l'a produit.
- Travail en parallèle : un worktree par branche (`.claude/worktrees/`, ignoré par git).
