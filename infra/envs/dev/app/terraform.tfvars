# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Version déployée : changer cette ligne dans un commit = déployer une autre image (traçable, réversible).
image_tag = "15d3e81d86af"

# Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : quota du compte rétabli à 1000 par le support.
# 1 exécution réservée ET plafonnée : jamais plus d'une question traitée à la fois en dev.
reserved_concurrency = 1
