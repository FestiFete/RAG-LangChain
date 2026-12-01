# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Plafond de la Lambda d'outils = réservation du BFF (questions simultanées) × RAG_MAX_TOOL_CONCURRENCY (appels
# d'outils simultanés par question, couche agent) : 1 × 2 en dev (PERF-F9). Un tour peut appeler plusieurs outils
# en parallèle (ToolNode) : au-delà du plafond, l'appel serait refusé et la question finirait en 503.
reserved_concurrency = 2
