# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Plafond de la Lambda d'outils : 2 appels simultanés au plus (l'agent appelle ses outils l'un après l'autre).
reserved_concurrency = 2
