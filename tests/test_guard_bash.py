"""Le garde-fou des commandes irréversibles (.claude/hooks/guard_bash.py, ADR-0097).

Un capteur qui n'est pas testé finit par ne plus rien attraper : chaque règle a un cas qui doit demander
confirmation, et les commandes courantes du travail en dev doivent passer sans question.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "guard_bash.py"
_spec = importlib.util.spec_from_file_location("guard_bash", HOOK)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


@pytest.mark.parametrize("command", [
    "terraform -chdir=infra/envs/prod/edge apply -auto-approve",
    "terraform -chdir=infra/account apply -var monthly_budget_usd=0.01",
    "cd infra/shared && terraform apply",
    "terraform -chdir=infra/envs/dev/agent destroy",
    "terraform -chdir=infra/envs/dev/bff apply -destroy",
    "terraform -chdir=infra/envs/dev/data state rm aws_s3vectors_index.this",
    "terraform force-unlock 1234",
    "scripts/apply-layer.sh envs/prod/observability",
    "scripts/apply-layer.sh account",
    "scripts/env.sh down dev",
    "scripts/env.sh up prod --yes",
    "scripts/env.sh up all",
    "scripts/everything.sh down --purge-parameters",
    "scripts/everything.sh up backups/vectors.json",
    "AWS_PROFILE=rag-dev aws s3 rm s3://rag-dev-web --recursive",
    "aws --profile rag-dev s3 rb s3://bucket",
    "aws ssm delete-parameter --name /rag/dev/x",
    "aws s3vectors delete-vectors --vector-bucket-name b --index-name i --keys k",
    "git push --force origin develop",
    "git push -f origin main",
])
def test_irreversible_or_outside_dev_asks(command):
    assert guard.reasons(command), command


@pytest.mark.parametrize("command", [
    "terraform -chdir=infra/envs/dev/agent apply",
    "terraform -chdir=infra/account plan",
    "scripts/apply-layer.sh envs/dev/bff",
    "scripts/env.sh status all",
    "scripts/env.sh up dev",
    "scripts/everything.sh inventory",
    "aws s3 ls",
    "aws ssm get-parameter --name /rag/dev/tools/function-name",
    "git push -u origin feat/harness-engineering",
    "uv run pytest -q",
    "grep -n destroy scripts/env.sh",
])
def test_routine_dev_work_passes(command):
    assert guard.reasons(command) == [], command


def test_apply_from_a_sensitive_working_directory_asks():
    assert guard.reasons("terraform apply", cwd="/repo/infra/envs/prod/data")
    assert guard.reasons("terraform apply", cwd="/repo/infra/envs/dev/data") == []


def run_hook(payload: str) -> str:
    return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, check=True).stdout


def test_hook_answers_ask_in_the_claude_code_format():
    out = json.loads(run_hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": "scripts/env.sh down dev"}})))
    assert out["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert "env.sh down" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_hook_stays_silent_on_routine_commands_and_bad_input():
    assert run_hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})) == ""
    assert run_hook("pas du JSON") == ""
