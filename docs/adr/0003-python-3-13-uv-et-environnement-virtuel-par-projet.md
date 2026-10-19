# ADR-0003 — Python 3.13, uv et environnement virtuel par projet

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V1 |

## Contexte

Chroma dépend d'`onnxruntime`, et LangChain de `pydantic-core` : ces paquets compilés n'avaient pas encore de *wheels* pour Python 3.14/3.15. L'utilisateur souhaite ne rien installer globalement.

## Décision

Python **3.13** géré par **uv**, avec un `.venv` propre au projet (`.python-version`, `pyproject.toml`, `uv.lock`).

## Options écartées

| Option | Raison |
|---|---|
| Python 3.14 / 3.15 | dépendances compilées indisponibles (vérifié par `uv pip compile --only-binary`) |
| Conteneur Docker pour l'application | friction (débogueur, réseau), et Ollama sans GPU dans Docker sur Mac |

## Conséquences

- + Isolation complète, reproductibilité (`uv.lock`)
- + Changement de version en une ligne
- - Revoir la version quand l'écosystème aura rattrapé Python 3.14+

## Références

- APPRENTISSAGE.md §1
