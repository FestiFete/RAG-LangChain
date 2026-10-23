# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Dev seulement : l'administrateur appelle la Gateway via le rôle testeur, jamais en direct (ADR-0075).
tester_permission_set = "AdministratorAccess"
