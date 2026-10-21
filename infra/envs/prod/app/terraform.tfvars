# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "prod"

# Version déployée : la MÊME image que celle évaluée en dev (étiquettes immuables, ADR-0044) — on promeut une
# image, on ne la reconstruit pas. La bascule de l'alias live n'a lieu que si le garde-fou est vert (ADR-0065).
image_tag = "5aebb2f0027e"

# Couche 3 de la défense en profondeur (ADR-0026) : 2 exécutions réservées et plafonnées en prod.
reserved_concurrency = 2
