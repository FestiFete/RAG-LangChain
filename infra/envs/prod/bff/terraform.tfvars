# Identité de la couche : doit correspondre au chemin (envs/<env>/<couche>), vérifié par scripts/check_layer_identity.py.
environment = "prod"

# Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : 2 questions traitées à la fois en prod (Q13).
reserved_concurrency = 2

# Filtre d'attaques de prompt (ADR-0096) : STANDARD seul (la mesure CLASSIC contre STANDARD est faite en dev), en
# mode détection tant que les faux positifs ne sont pas nuls.
guardrail_tiers = ["STANDARD"]
guardrail_tier  = "STANDARD"
guardrail_mode  = "detect"
