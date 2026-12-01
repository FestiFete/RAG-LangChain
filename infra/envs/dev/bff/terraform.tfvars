# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "dev"

# Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : 1 question traitée à la fois en dev, comme l'ancienne
# Lambda d'agent ; chaque question réveille le Runtime et appelle le modèle.
reserved_concurrency = 1

# Filtre d'attaques de prompt (C2, ADR-0096) : les deux niveaux, pour les comparer sur le jeu adversarial ; le BFF
# applique STANDARD (français pris en charge par les deux, mais seul STANDARD détecte la fuite du prompt système),
# en mode détection tant que les faux positifs ne sont pas mesurés.
guardrail_tiers = ["CLASSIC", "STANDARD"]
guardrail_tier  = "STANDARD"
guardrail_mode  = "detect"
