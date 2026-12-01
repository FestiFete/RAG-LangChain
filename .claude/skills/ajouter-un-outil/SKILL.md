---
name: ajouter-un-outil
description: Ajouter ou modifier un outil de l'agent RAG (Lambda d'outils derrière la Gateway AgentCore et Cedar). À utiliser dès qu'on crée, renomme, retire un outil ou change ses arguments, son schéma ou ses droits.
---

# Ajouter (ou modifier) un outil de l'agent

Un outil traverse **quatre mondes** : le code de la Lambda d'outils, la Gateway (schéma + Cedar), l'agent, et les
mesures. En oublier un donne un outil invisible, refusé par Cedar (`denied_by_policy`) ou jamais testé.
Références : ADR-0072 (Lambda d'outils), ADR-0074/0075 (Gateway), ADR-0076/0077 (Cedar), ADR-0078 (découverte).

## 0. Avant d'écrire
- Nom en `snake_case`, verbe + objet (`get_article`, `search_constitution`). Arguments simples, bornés.
- Une décision structurante (nouvel accès AWS, nouvelle donnée exposée, nouvel appelant) → un ADR
  (compétence `nouvel-adr`), écrit dans la même PR.

## 1. Lambda d'outils (`src/rag_tools/`, zip, sans LangChain)
- [ ] `tools.py` : la méthode sur `Tools`, avec validation des arguments (`InvalidArguments` → message renvoyé
      à l'agent pour qu'il corrige son appel). Un service amont en panne lève une exception (→ `isError` → 503).
- [ ] `handler.py` : l'entrée dans le dictionnaire de dispatch (`"<outil>": lambda: tools.<outil>(...)`).
- [ ] `tool_schemas.json` : nom, description (c'est elle que lit le LLM), `inputSchema` JSON Schema.
- [ ] `__init__.py` : la liste des outils dans la docstring.
- [ ] `tests/test_tools.py` : cas nominal, arguments refusés, service amont en panne.

## 2. Droits AWS de la Lambda (`infra/modules/rag-tools/main.tf`)
- [ ] Seulement si l'outil appelle une API AWS nouvelle : l'action la plus étroite, sur la ressource exacte.
- [ ] Vérifier la limite de permissions (`infra/shared`) et le coupe-circuit (`infra/modules/budget-guard`) ;
      puis `scripts/simulate_iam.py` (ajouter un cas si le droit est nouveau).

## 3. Gateway et Cedar (`infra/layers/gateway/`)
- [ ] `main.tf` : ajouter l'outil au `for_each` des politiques, et à `instructions` si la phrase les énumère.
- [ ] `policies/<outil>.cedar.tftpl` : un `permit` limité aux appelants prévus (`callers`) et, si possible,
      aux valeurs d'arguments attendues (Cedar n'a pas de regex : listes fermées, comme `articles.json`).
      Sans politique, Cedar en mode ENFORCE refuse l'outil.
- [ ] `scripts/generate_policy.py` : la phrase par défaut décrit chaque outil ; la tenir à jour.

## 4. Agent (`src/rag_app/`)
- [ ] En AgentCore, l'outil est découvert dans la Gateway (`gateway.py`, ADR-0078) : rien à câbler.
- [ ] En local (Chroma/Ollama), `agent.py` déclare les outils locaux : ajouter l'équivalent si l'outil doit
      fonctionner hors AWS.
- [ ] `SYSTEM_PROMPT` : dire QUAND utiliser l'outil (jamais décrire son fonctionnement au visiteur, C2b).
- [ ] `tests/test_agent.py`, `tests/test_gateway.py` : routage et nom d'outil.

## 5. Contrôles, puis dev
- [ ] `uv run ruff check . && uv run pytest -q`, puis `uvx pre-commit@4.7.0 run --all-files`.
- [ ] PR → plan de chaque couche touchée (commentaire de la CI). Appliquer en dev, dans l'ordre :
      `tools` → `gateway` (→ `agent` si l'image change : `scripts/push-image.sh`).
- [ ] `scripts/call_tool.py dev <outil> '<json>'` (Lambda seule), puis `scripts/call_gateway.py` (Cedar).
- [ ] Garde-fous : `scripts/evaluate_agentcore.py dev --gate` et `scripts/evaluate_adversarial.py dev --gate`
      (ajouter au jeu adversarial un cas qui tente de détourner le nouvel outil).
- [ ] Si l'outil touche à la recherche : `scripts/evaluate_retrieval.py dev` avant / après.
- [ ] La prod : jamais sans demander (CLAUDE.md, « Autonomie »).
