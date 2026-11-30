#!/usr/bin/env bash
# Déployer, détruire ou vérifier un environnement complet (dev, prod), couche par couche (ADR-0068).
#
#   scripts/env.sh status dev|prod|all            # chaque couche : à jour, écart, ou absente
#   scripts/env.sh up     dev|prod|all [--yes]    # data → tools → gateway → agent → bff → edge → observability,
#                                                   puis account (coupe-circuit des rôles neufs, TF-F11)
#                                                   (index vide : VECTORS_BACKUP=<fichier> pour restaurer)
#   scripts/env.sh down   dev|prod|all [--yes]    # observability → edge → bff → agent → gateway → tools
#
# À lancer avec une identité administrateur (AWS_PROFILE=rag-dev, session SSO active).
#
# Ce qui n'est JAMAIS détruit ici : la couche data (vecteurs : les recalculer coûte des appels à Bedrock ; protégés
# par prevent_destroy), les couches shared (images ECR, OIDC), account (budget et coupe-circuit) et bootstrap (état).
# L'architecture étant à l'usage, « down » économise peu (quelques centimes par mois) : il sert surtout à
# retirer la démo d'Internet. Après un « up », l'adresse CloudFront et la Function URL sont NOUVELLES.
#
# Chaque couche : plan enregistré, résumé, confirmation, puis application de CE plan (jamais un autre).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

ACTION="${1:-}"
TARGET="${2:-}"
YES=false
[[ "${3:-}" == "--yes" ]] && YES=true
REGION="${AWS_REGION:-eu-west-3}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[[ "$ACTION" =~ ^(status|up|down)$ && "$TARGET" =~ ^(dev|prod|all)$ ]] || usage

case "$ACTION:$TARGET" in
  down:all) ENVS=(prod dev) ;;  # prod d'abord
  *:all) ENVS=(dev prod) ;;
  *) ENVS=("$TARGET") ;;
esac

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
confirm() {  # confirm <question> [mot attendu]
  $YES && return 0
  local answer
  if [[ -n "${2:-}" ]]; then
    read -r -p "$1 Tape « $2 » pour confirmer : " answer
    [[ "$answer" == "$2" ]]
  else
    read -r -p "$1 [o/N] " answer
    [[ "$answer" =~ ^[oOyY]$ ]]
  fi
}

# Paramètre absent → chaîne vide, SANS échec : avec set -e, « x="$(param …)" » arrêterait le script (code 254).
param() { aws ssm get-parameter --region "$REGION" --name "$1" --query Parameter.Value --output text 2>/dev/null || true; }

# Plan enregistré puis application de CE plan. Code de retour : 0 appliqué ou rien à faire, 1 refusé.
run_layer() {  # run_layer <env> <couche> <plan|destroy>     (env « - » : couche de compte, infra/<couche>)
  local env="$1" layer="$2" mode="$3" dir="infra/envs/$1/$2" plan="$WORK/$1-$2.tfplan" out="$WORK/$1-$2.txt" code
  [[ "$env" == - ]] && dir="infra/$layer"
  # Couche pas encore écrite pour cet environnement (ex. prod/tools avant C4) : rien à faire.
  [[ -d "$dir" ]] || { echo "   $env/$layer : pas de racine dans ce dépôt, ignorée"; return 0; }
  terraform -chdir="$dir" init -input=false -no-color >/dev/null
  set +e
  if [[ "$mode" == destroy ]]; then
    terraform -chdir="$dir" plan -destroy -input=false -no-color -detailed-exitcode -out="$plan" >"$out" 2>&1
  else
    terraform -chdir="$dir" plan -input=false -no-color -detailed-exitcode -out="$plan" >"$out" 2>&1
  fi
  code=$?
  set -e
  if [[ $code -eq 1 ]]; then
    cat "$out" >&2
    echo "❌ $env/$layer : plan en erreur" >&2
    return 1
  fi
  local summary
  summary="$(grep -E '^(Plan: |No changes\.)' "$out" | head -1)"
  if [[ $code -eq 0 ]]; then
    echo "   $env/$layer : rien à faire ($summary)"
    return 0
  fi
  grep -E '^\s+# .* (will|must) be ' "$out" | sed 's/^ */     /' | head -30
  echo "   $env/$layer : $summary"
  confirm "   Appliquer ce plan ?" || { echo "   $env/$layer : abandon."; return 1; }
  terraform -chdir="$dir" apply -input=false -no-color "$plan" | tail -1
}

layer_status() {  # layer_status <env> <couche>
  local dir="infra/envs/$1/$2" code
  [[ -d "$dir" ]] || { echo "   ➖ $1/$2 : pas de racine dans ce dépôt"; return 0; }
  terraform -chdir="$dir" init -input=false -no-color >/dev/null
  set +e
  terraform -chdir="$dir" plan -input=false -no-color -detailed-exitcode >"$WORK/s.txt" 2>&1
  code=$?
  set -e
  case $code in
    0) echo "   ✅ $1/$2 : à jour" ;;
    2) if grep -qE '^Plan: [1-9][0-9]* to add, 0 to change, 0 to destroy' "$WORK/s.txt" && ! grep -q 'Refreshing state' "$WORK/s.txt"; then
         echo "   ⬜ $1/$2 : absente ($(grep -E '^Plan:' "$WORK/s.txt"))"
       else
         echo "   ⚠️  $1/$2 : écart ($(grep -E '^Plan:' "$WORK/s.txt"))"
       fi ;;
    *) local errors missing
       errors="$(grep -c '^Error: ' "$WORK/s.txt" || true)"
       missing="$(grep -cE "^Error: reading (SSM Parameter .*|ECR Images: )couldn't find resource|^Au moins un rôle à protéger" "$WORK/s.txt" || true)"  # ADR-0088
       if [[ -z "$(terraform -chdir="$dir" state list 2>/dev/null)" && "$errors" -gt 0 && "$errors" -eq "$missing" ]]; then
         echo "   ⬜ $1/$2 : absente (couches dont elle dépend non déployées)"
       else
         echo "   ❌ $1/$2 : plan en erreur"
       fi ;;
  esac
}

# --- Vérifications préalables ---------------------------------------------------------------------------------
aws sts get-caller-identity --query Arn --output text >/dev/null \
  || { echo "Session AWS absente ou expirée : aws sso login --profile rag-dev" >&2; exit 1; }
if [[ "$ACTION" != status ]] && ! python3 scripts/check_layer_identity.py >/dev/null; then
  echo "Identité des couches non conforme : python3 scripts/check_layer_identity.py" >&2
  exit 1
fi

for env in "${ENVS[@]}"; do
  case "$ACTION" in
    status)
      say "État de $env"
      for layer in data tools gateway agent bff edge observability; do layer_status "$env" "$layer"; done
      ;;

    up)
      say "Déploiement de $env"
      # L'image de l'agent désignée par l'environnement doit exister (ADR-0080) : sinon, la couche agent échouerait
      # au milieu du déploiement. Prod avant C4 n'a pas encore de couche agent.
      if [[ -f "infra/envs/$env/agent/terraform.tfvars" ]]; then
        tag="$(sed -nE 's/^image_tag *= *"([0-9a-f]{12})".*/\1/p' "infra/envs/$env/agent/terraform.tfvars")"
        repo="$(param /rag/shared/agent-registry/repository-name)"
        aws ecr describe-images --region "$REGION" --repository-name "$repo" --image-ids imageTag="$tag" >/dev/null 2>&1 \
          || { echo "❌ Image de l'agent $tag absente d'ECR : scripts/push-image.sh, puis image_tag (ADR-0080)" >&2; exit 1; }
      fi

      run_layer "$env" data plan || exit 1
      # Index vide (environnement recréé) : restaurer les vecteurs SANS Bedrock (ADR-0066, ADR-0069) :
      # depuis la sauvegarde VECTORS_BACKUP si elle est donnée, sinon depuis l'index de dev (pour prod).
      bucket="$(param "/rag/$env/vector-store/bucket-name")"; index="$(param "/rag/$env/vector-store/index-name")"
      first="$(aws s3vectors list-vectors --region "$REGION" --vector-bucket-name "$bucket" --index-name "$index" \
        --max-results 1 --query 'vectors[0].key' --output text 2>/dev/null || true)"
      if [[ -z "$first" || "$first" == None ]]; then
        if [[ -n "${VECTORS_BACKUP:-}" ]]; then
          echo "   Index $env vide : restauration depuis $VECTORS_BACKUP"
          uv run python scripts/copy_vectors.py import "$VECTORS_BACKUP" "$env"
        elif [[ "$env" != dev ]]; then
          echo "   Index $env vide : copie des vecteurs depuis dev"
          uv run python scripts/copy_vectors.py dev "$env"
        else
          echo "   ⚠️  Index dev vide : VECTORS_BACKUP=<fichier>, ou ingestion (python -m rag_app.ingest, appels Bedrock)"
        fi
      fi
      run_layer "$env" tools plan || exit 1
      run_layer "$env" gateway plan || exit 1
      run_layer "$env" agent plan || exit 1
      run_layer "$env" bff plan || exit 1
      run_layer "$env" edge plan || exit 1
      run_layer "$env" observability plan || exit 1

      # Le coupe-circuit ne protège que les rôles présents à SON dernier apply (TF-F11) : on le réapplique après
      # chaque déploiement, pour couvrir aussitôt un rôle neuf (Runtime, outils).
      run_layer - account plan || exit 1
      # Les traces de tout le compte (aws/spans, créé par X-Ray à la première trace) : 7 jours, comme la promesse de
      # la page (SEC-F13). Absent tant qu'aucune trace n'est arrivée : relancer « up » ou « status » plus tard.
      if aws logs put-retention-policy --region "$REGION" --log-group-name aws/spans --retention-in-days 7 2>/dev/null; then
        echo "   aws/spans : conservation 7 jours"
      else
        echo "   ⚠️  aws/spans absent (aucune trace encore) : conservation à régler après la première question"
      fi

      domain="$(param "/rag/$env/edge/distribution-domain")"
      topic="$(param "/rag/$env/observability/alerts-topic-arn")"
      if aws sns list-subscriptions-by-topic --region "$REGION" --topic-arn "$topic" \
           --query 'Subscriptions[].SubscriptionArn' --output text | grep -q PendingConfirmation; then
        echo "   ⚠️  Alertes $env : confirme l'e-mail « Subscription Confirmation » (sinon aucune alerte n'arrive)"
      fi
      say "✅ $env : https://$domain"
      ;;

    down)
      say "Destruction de $env (observability → edge → bff → agent → gateway → tools ; data, images, état et budget conservés)"
      confirm "⚠️  La démo $env sera retirée d'Internet." "$env" || { echo "Abandon."; exit 1; }
      for layer in observability edge bff agent gateway tools; do
        run_layer "$env" "$layer" destroy || exit 1
      done
      say "✅ $env détruit (couche data conservée). Pour le recréer : scripts/env.sh up $env"
      echo "   Rappel : une fusion dans develop redéploie dev par deploy-dev, sauf interrupteur coupé :"
      echo "   gh variable set DEV_DEPLOY_ENABLED --body false (ADR-0073)."
      ;;
  esac
done
