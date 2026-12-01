# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "prod"

# Exécutions réservées de la Lambda d'outils : le BFF de prod traite 2 questions à la fois (Q13), et chacune peut
# appeler plusieurs outils en parallèle (max_tool_concurrency) ; le double de la dev.
reserved_concurrency = 4
