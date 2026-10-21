# ADR-0048 — Mémoire de la Lambda : 1024 Mo conservés après mesure

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P3.5) |

## Contexte

Premier déploiement de `rag-dev-api` (ADR-0047) avec 1024 Mo. Mesures (lignes `REPORT`, Logs Insights) :

| Démarrage | Init | 1ʳᵉ invocation | Facturé |
|---|---|---|---|
| Tout premier (image pas encore en cache) | 7,2 s | 7,1 s | 14,3 s |
| À froid, image en cache | 0,9 à 1,1 s | 2,3 à 2,5 s | 3,2 à 3,6 s |
| À chaud | — | 1,5 à 2,2 s | 1,5 à 2,2 s |

`Max Memory Used` : **209 Mo** sur 1024. Coût par question : calcul ≈ 0,00003 $ ; Bedrock ≈ 0,0027 $ (36 122 tokens d'entrée et 1 554 de sortie pour 18 questions).

## Décision

Conserver **1024 Mo**. Ne pas optimiser le démarrage à froid (construction du graphe à l'initialisation, *provisioned concurrency*, *SnapStart*).

## Options écartées

| Option | Raison |
|---|---|
| 256 ou 512 Mo | Économie ≈ 1 % du coût par question (le calcul pèse 1 % face à Bedrock) ; puissance de calcul réduite d'autant → imports et démarrage à froid plus lents |
| *Provisioned concurrency* | Facturée en permanence ; inutile pour ~1 s de démarrage à froid typique |
| Construire le graphe pendant l'initialisation | Gain marginal mesuré (≈ 0,3 s) ; l'initialisation est facturée elle aussi |

## Conséquences

- + Latence perçue : ~2 s à chaud, ~3,5 s à froid ; seul le tout premier démarrage après un déploiement est lent (~15 s)
- + Le pilier Coûts est appliqué à ce qui domine la facture (Bedrock), pas au détail
- - 80 % de la mémoire inutilisée : à réévaluer à l'audit (P7) avec un outil de réglage (*AWS Lambda Power Tuning*)

## Références

- APPRENTISSAGE.md §35 ; [Démarrage à froid et images](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html)
