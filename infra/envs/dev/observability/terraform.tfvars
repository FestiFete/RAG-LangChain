# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Bascule (P8.6c, ADR-0083) : /api/* sert le BFF, devant l'agent sur AgentCore Runtime. Retour arrière : « api ».
api_component = "bff"
