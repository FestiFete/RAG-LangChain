# ADR-0043 — Quota Lambda : retour à la valeur par défaut par ticket, réservation différée

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0026) — **réalisé** : quota rétabli à 1000, réservation de 1 en dev appliquée | 2026-10-19 | Production (P3.1) |

## Contexte

La couche 3 de la défense en profondeur (ADR-0026) réserve **2 exécutions simultanées en prod et 1 en dev**. Or :

| Quota « Concurrent executions » (`L-B99A9384`, `eu-west-3`) | Valeur |
|---|---|
| Valeur **par défaut** d'AWS | 1000 |
| Valeur **appliquée** au compte (compte récent) | **10** |

Lambda impose de laisser **10 exécutions non réservées** : avec 10 au total, aucune réservation n'est possible. La demande d'augmentation via *Service Quotas* (`request-service-quota-increase`, valeur 100) est **refusée** : « You must provide a quota value greater than the default quota value of 1000.0 ». Ce formulaire sert à **dépasser** la valeur par défaut, pas à y **revenir**.

## Décision

- **Ticket au support AWS** (*Service limit increase*, gratuit avec le support Basic) demandant le **retour à 1000**, la valeur par défaut, la plus simple à accorder. Soumis le 2026-10-19.
- **Réservation différée** : le module `rag-api` expose une variable `reserved_concurrency` **facultative** (`null` = pas de réservation). Tant que le ticket n'est pas accordé, elle reste à `null` ; elle passera à 1 (dev) et 2 (prod) ensuite, par un simple `terraform apply`.
- **En attendant**, la limite de 10 du compte sert de plafond grossier : la Lambda ne peut pas dépasser 10 exécutions simultanées. Les couches 1, 4, 5 et 6 restent en place.

## Options écartées

| Option | Raison |
|---|---|
| Demander 100 via Service Quotas | Refusé : valeur inférieure à la valeur par défaut |
| Demander 1001 via Service Quotas | Contourne le circuit prévu ; une valeur au-dessus du standard est plus difficile à justifier pour un compte récent |
| Attendre la remontée automatique | Aucun délai garanti |
| Bloquer P3 jusqu'à l'accord | Inutile : le plafond de 10 et les autres couches suffisent pour le dev |

## Conséquences

- + P3 avance sans attendre le support
- + Un quota élevé ne coûte rien : c'est la **réservation par fonction** qui borne la dépense
- - Tant que le ticket n'est pas accordé, dev et prod partagent le même plafond de 10 (un emballement en dev peut priver la prod)
- - Délai de réponse du support non maîtrisé (quelques heures à quelques jours)

## Références

- APPRENTISSAGE.md §30 ; ADR-0026 (couche 3)
- [Quotas Lambda](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html) ; [Réservation de la concurrence](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)
