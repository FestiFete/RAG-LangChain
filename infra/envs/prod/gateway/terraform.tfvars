# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "prod"

# Pas de rôle testeur en prod (tester_permission_set reste null) : seul l'agent appelle la Gateway (ADR-0075).
