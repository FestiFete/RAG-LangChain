# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "prod"

# Version déployée : la prod ne construit jamais d'image, elle déploie celle que la dev a construite et évaluée
# (deploy-prod vérifie qu'elle existe dans ECR). Changer cette ligne dans une release = déployer une autre image.
image_tag = "fc7d1249601e"

# Traces (P8.8, ADR-0085) : en prod, le contenu des conversations est masqué avant l'envoi.
trace_content = false

# Aucun autre appelant que le BFF (ADR-0098 : la CI n'évalue le candidat qu'en dev).
candidate_invoker_role_names = []
