# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : 1 question traitée à la fois en dev, comme l'ancienne
# Lambda d'agent ; chaque question réveille le Runtime et appelle le modèle.
reserved_concurrency = 1
