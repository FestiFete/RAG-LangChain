# ADR-0071 — Une couche absente n'est pas une erreur

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0057, ADR-0068, ADR-0069) | 2026-10-22 | Production (P7) |

## Contexte

Après une destruction partielle (`scripts/env.sh down`, ou un `everything.sh down` interrompu), il ne restait que le socle : l'état, `shared` et les données dev. Deux défauts sont alors apparus :

1. **Dans la CI**, chaque PR échouait sur **6 plans** (`account`, dev `edge` et `observability`, prod `app`, `edge` et `observability`). Ces couches n'existent pas, et leur plan lit les contrats SSM de couches elles-mêmes absentes : `Error: reading SSM Parameter (/rag/dev/api/function-url): couldn't find resource`. Ce rouge était permanent et ne disait rien d'utile.
2. **`everything.sh down` s'arrêtait en silence** à l'étape des données. `bucket="$(param /rag/prod/vector-store/bucket-name)"` : le paramètre n'existe pas, `aws` sort avec le code 254, et `set -e` arrête le script. Le bucket d'état et `shared` restaient donc en place (reproduit).

## Décision

- **Couche « absente »** (code 3 dans la CI, ⬜ dans `env.sh status`) si et seulement si :
  - son **état est vide** ;
  - le plan échoue ;
  - **toutes** ses erreurs sont « contrat SSM introuvable ».

  Une couche qui a des ressources, ou une autre erreur dans le plan, **reste un échec**.
- Le commentaire de PR l'affiche : « ⏭️ absente (couches dont elle dépend non déployées) ».
- `param()` renvoie une chaîne vide **sans échouer** quand le paramètre n'existe pas (`|| true`), dans les deux scripts.

## Options écartées

| Option | Raison |
|---|---|
| Ignorer toute erreur de plan quand l'état est vide | Masquerait une vraie erreur de code dans une couche pas encore déployée |
| Retirer les couches absentes de la matrice | Il faudrait éditer le workflow à chaque destruction ou reconstruction |
| Lire les contrats avec une valeur par défaut | Le plan d'une couche sans ses dépendances n'a pas de sens ; mieux vaut le dire |

## Conséquences

- + Les PR restent vertes quand l'infrastructure est volontairement réduite, et une vraie erreur reste rouge. Contre-épreuve : « contrat manquant + autre erreur » → échec.
- + `down` est rejouable depuis n'importe quel état partiel.
- - Une couche absente n'est plus planifiée tant que ses dépendances n'existent pas ; c'est le comportement attendu.

## Références

- ADR-0057, ADR-0068, ADR-0069 ; APPRENTISSAGE.md §60
