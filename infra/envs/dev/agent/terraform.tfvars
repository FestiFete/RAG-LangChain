# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Version déployée : changer cette ligne dans un commit = déployer une autre image (scripts/push-image.sh runtime).
image_tag = "fc7d1249601e"

# Traces (P8.8, ADR-0085) : en dev, le contenu des conversations reste visible (comprendre, évaluer). Prod : masqué.
trace_content = true

# La CI évalue la version candidate (endpoint DEFAULT) avant de basculer « live » (C3, ADR-0098) : son rôle de
# déploiement rejoint le BFF parmi les appelants du Runtime. En dev seulement.
candidate_invoker_role_names = ["github-rag-ci-deploy"]
