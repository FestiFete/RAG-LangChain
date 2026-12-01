#!/usr/bin/env python3
"""Garde-fou des commandes irréversibles (harness, ADR-0097) : hook PreToolUse de Claude Code sur Bash.

Claude Code envoie l'appel en JSON sur l'entrée standard. Si la commande peut détruire quelque chose ou touche
une couche hors de la dev (prod, account, shared, bootstrap), le hook répond « ask » : Claude Code demande alors
une confirmation humaine, quel que soit le mode de permission. Sinon il ne répond rien et le circuit normal
s'applique. Il ne refuse jamais : la décision reste à la personne (voir CLAUDE.md, « Autonomie »).

Bibliothèque standard seulement : le hook tourne avec le python3 du système, hors de l'environnement uv.
Testé par tests/test_guard_bash.py.
"""

import json
import re
import sys

# Couches dont l'application demande toujours un humain : la prod, et ce qui est partagé par tous les environnements.
SENSITIVE_LAYER = re.compile(r"(?:^|[/\s=\"'])(?:infra/)?(?:envs/prod(?:/|\b)|account\b|shared\b|bootstrap\b)")
SENSITIVE_DIR = re.compile(r"infra/(?:envs/prod|account|shared|bootstrap)(?![\w-])")

RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bterraform\b[^;&|]*\bdestroy\b"), "destruction Terraform"),
    (re.compile(r"\bterraform\b[^;&|]*\bapply\b[^;&|]*-destroy\b"), "destruction Terraform (apply -destroy)"),
    (re.compile(r"\bterraform\b[^;&|]*\b(?:state\s+(?:rm|mv|push|replace-provider)|force-unlock)\b"),
     "état Terraform modifié à la main"),
    (re.compile(r"scripts/everything\.sh\s+(?:up|down)\b"), "destruction ou reconstruction intégrale (everything.sh)"),
    (re.compile(r"scripts/env\.sh\s+down\b"), "retrait d'un environnement (env.sh down)"),
    (re.compile(r"scripts/env\.sh\s+up\s+(?:prod|all)\b"), "déploiement de la prod (env.sh up)"),
    # Les options peuvent précéder le service (« aws --profile rag-dev s3 rm ») : on cherche dans tout le segment.
    (re.compile(r"\baws\b[^;&|]*\ss3\s+(?:rm|rb)\b"), "suppression S3"),
    (re.compile(r"\baws\b[^;&|]*\s(?:delete|remove|terminate|purge|deregister)-[\w-]+"), "suppression AWS"),
    (re.compile(r"\bgit\s+push\b(?=[^;&|]*(?:--force\b|--force-with-lease\b|\s-f\b))(?=[^;&|]*\b(?:develop|main)\b)"),
     "réécriture forcée de develop ou main"),
]


def terraform_apply_target(command: str, cwd: str) -> str | None:
    """« terraform apply » sur une couche sensible (par -chdir, par un cd, ou par le répertoire courant)."""
    for segment in re.split(r"[;&|]+", command):
        if not re.search(r"\bterraform\b.*\bapply\b", segment):
            continue
        chdir = re.search(r"-chdir=(\S+)", segment)
        target = chdir.group(1) if chdir else cwd
        if SENSITIVE_DIR.search(target.strip("\"'")) or SENSITIVE_DIR.search(command):
            return "application Terraform hors de la dev (prod, account, shared ou bootstrap)"
    return None


def apply_layer_target(command: str) -> str | None:
    """scripts/apply-layer.sh <couche> : la couche est relative à infra/ (envs/dev/agent, account…)."""
    for layer in re.findall(r"scripts/apply-layer\.sh\s+(\S+)", command):
        if SENSITIVE_LAYER.search(" " + layer.strip("\"'")):
            return f"application de la couche {layer} hors de la dev"
    return None


def reasons(command: str, cwd: str = "") -> list[str]:
    found = [reason for pattern, reason in RULES if pattern.search(command)]
    found += [r for r in (terraform_apply_target(command, cwd), apply_layer_target(command)) if r]
    return list(dict.fromkeys(found))


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # entrée illisible : le hook ne bloque pas Claude Code pour autant
    command = (event.get("tool_input") or {}).get("command") or ""
    found = reasons(command, event.get("cwd") or "")
    if found:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": "Garde-fou du dépôt (CLAUDE.md, ADR-0097) : " + " ; ".join(found)
                + ". Une personne doit confirmer.",
            }
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
