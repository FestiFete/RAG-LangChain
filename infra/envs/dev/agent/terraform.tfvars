# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Version déployée : changer cette ligne dans un commit = déployer une autre image (scripts/push-image.sh runtime).
image_tag = "f852c1de468e"

# Traces (P8.8, ADR-0085) : en dev, le contenu des conversations reste visible (comprendre, évaluer). Prod : masqué.
trace_content = true
