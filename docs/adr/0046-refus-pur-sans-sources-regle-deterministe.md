# ADR-0046 — Refus pur sans sources : règle déterministe

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P3.3 bis) |

## Contexte

Test de l'image dans l'émulateur Lambda (P3.3) : pour « Quelle est la recette de la tarte tatin ? », l'API renvoyait la phrase de refus, **suivie d'un commentaire**, et **4 sources sans rapport** (articles 67, 72-3…). Sur la page publique, ces sources passeraient pour des justifications.

Première correction (« toute réponse qui commence par le refus devient le refus seul, sans sources ») : l'évaluation a régressé (recherche 11/11 → 10/11, mots-clés 13/13 → 12/13). Sur la question piège « Pourquoi le mandat du Président est-il de sept ans ? », le modèle répond le refus **puis une correction sourcée** (« cinq ans (article 6), non sept ans ») : utile, et supprimée à tort.

## Décision

Dans `rag_app.agent.ask()` (donc pour l'API **et** pour l'évaluation) :

- un **refus pur** = la réponse commence par la phrase de refus (guillemets tolérés) **et** la suite ne contient **aucune citation** (« page N », « article N ») ;
- un refus pur est ramené à **la phrase seule, sans sources** ; `Answer.refused = True`, journalisé (`"refused": true`) ;
- un refus suivi d'une correction **sourcée** est conservé tel quel, avec ses sources.

## Options écartées

| Option | Raison |
|---|---|
| Tout refus (début de réponse) → phrase seule | Supprime les corrections sourcées des questions pièges (régression mesurée) |
| Corriger seulement le prompt | Non déterministe : le modèle peut toujours ajouter un commentaire |
| Ne garder que les sources citées par la réponse | Plus général mais plus fragile (formats de citation variés) ; à reconsidérer si besoin |

## Conséquences

- + Plus de sources trompeuses sur une question hors sujet ; règle testée (42 tests)
- + Évaluation inchangée : recherche 100 %, mots-clés 13/13, citations 10/10
- + Le taux de refus devient mesurable dans CloudWatch (`refused`)
- - Un refus suivi d'un commentaire citant un article sans rapport garderait ses sources (cas non observé)

## Références

- APPRENTISSAGE.md §33 ; `tests/test_agent.py` (`test_is_refusal`, `test_refusal_*`)
