#!/usr/bin/env bash
# Applique UNE couche Terraform de façon vérifiable (P6.3, ADR-0058) : plan enregistré, puis application de
# CE plan, et de lui seul (rien ne peut changer entre ce qui est affiché et ce qui est appliqué).
#
#   scripts/apply-layer.sh envs/dev/app
#
# Dans GitHub Actions : résumé du plan dans le récapitulatif du job, sortie « changed=true|false ».
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

LAYER="$1"
DIR="infra/$LAYER"
PLAN="$(mktemp -d)/$(basename "$LAYER").tfplan"
OUTPUT="$(mktemp)"

terraform -chdir="$DIR" init -input=false -no-color >/dev/null

# -detailed-exitcode : 0 = aucun changement, 2 = changements, 1 = erreur.
set +e
terraform -chdir="$DIR" plan -input=false -no-color -detailed-exitcode -out="$PLAN" >"$OUTPUT" 2>&1
code=$?
set -e

summary="$(grep -E '^(Plan: |No changes\.)' "$OUTPUT" || echo "erreur du plan")"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  # shellcheck disable=SC2016  # accents graves voulus : code Markdown dans le récapitulatif
  printf '### `%s`\n\n%s\n\n' "$LAYER" "$summary" >>"$GITHUB_STEP_SUMMARY"
fi

case "$code" in
  0)
    echo "$LAYER : aucun changement"
    changed=false
    ;;
  2)
    cat "$OUTPUT"
    terraform -chdir="$DIR" apply -input=false -no-color "$PLAN"
    changed=true
    ;;
  *)
    cat "$OUTPUT" >&2
    exit 1
    ;;
esac

if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  echo "changed=$changed" >>"$GITHUB_OUTPUT"
fi
