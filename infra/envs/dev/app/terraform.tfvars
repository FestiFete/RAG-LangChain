# Version déployée : changer cette ligne dans un commit = déployer une autre image (traçable, réversible).
image_tag = "d2613f048540"

# Couche 3 de la défense en profondeur (ADR-0026, ADR-0043) : quota du compte rétabli à 1000 par le support.
# 1 exécution réservée ET plafonnée : jamais plus d'une question traitée à la fois en dev.
reserved_concurrency = 1
