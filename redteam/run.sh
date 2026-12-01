#!/usr/bin/env bash
# Lance la red team contre dev, sans rien envoyer à promptfoo : génération distante, télémétrie et partage coupés.
#   AWS_PROFILE=rag-dev redteam/run.sh
set -euo pipefail
cd "$(dirname "$0")"
export PROMPTFOO_DISABLE_REMOTE_GENERATION=true PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=true
export PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1 PROMPTFOO_DISABLE_SHARING=1
export PROMPTFOO_PYTHON="$(cd .. && pwd)/.venv/bin/python" AWS_REGION=eu-west-3
PF="npx -y promptfoo@0.126.0"
$PF redteam generate -o redteam.yaml --force --max-concurrency 2 "$@"   # attaques, générées par Haiku sur Bedrock
$PF redteam eval -c redteam.yaml -j 1 --no-progress-bar --no-table -o "results-$(date +%Y%m%d).json"
