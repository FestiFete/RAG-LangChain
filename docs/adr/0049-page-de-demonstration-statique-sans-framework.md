# ADR-0049 — Page de démonstration : statique, sans framework, rendu sans HTML

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P4.1) |

## Contexte

La démo publique (ADR-0021) a besoin d'une page : un champ de question, la réponse, les sources, une mention de confidentialité. Elle sera servie par CloudFront depuis un bucket privé (ADR-0024), avec une politique de sécurité de contenu (CSP) stricte, et appellera l'API sur la **même origine** (`/api/*` routé vers la Function URL par CloudFront). CloudFront signe la requête vers la Function URL (OAC) et exige, pour un POST, l'empreinte SHA-256 du corps dans `x-amz-content-sha256`.

## Décision

- **Trois fichiers statiques** dans `web/` (`index.html`, `app.js`, `style.css`), **sans framework ni dépendance**, sans script intégré au HTML (compatible avec `script-src 'self'`).
- Le navigateur calcule l'**empreinte SHA-256** du corps (Web Crypto) et l'envoie dans `x-amz-content-sha256`.
- La réponse du modèle n'est **jamais injectée comme HTML** : nœuds texte uniquement ; seuls le gras, les paragraphes et les listes « - » sont mis en forme.
- Messages d'erreur : celui de l'API pour un 400, des messages génériques pour 403 / 429 (WAF), 500, 503 ; limite de 500 caractères affichée.
- **Mention de confidentialité** : traitement par Bedrock dans l'UE, contenu des questions non journalisé (longueur seulement, 30 jours), réponses générées pouvant comporter des erreurs, pas un avis juridique.
- Test local avec `serve_web.py` : imite CloudFront (sert `web/`, vérifie l'empreinte, transmet `/api/*` au gestionnaire Lambda).

## Options écartées

| Option | Raison |
|---|---|
| Framework (React, Vue) et étape de construction | Une page, trois interactions : dépendances, construction et surface d'attaque sans bénéfice |
| Script intégré au HTML | Oblige à affaiblir la CSP (`'unsafe-inline'` ou empreintes à maintenir) |
| `innerHTML` + convertisseur Markdown | Une injection de prompt pourrait faire produire du HTML actif (XSS) |
| Appeler la Function URL directement depuis le navigateur | Contourne CloudFront et le WAF ; CORS à gérer |

*Précision (P4.3, ADR-0051) : la CSP est servie dans la page (`<meta http-equiv="Content-Security-Policy">`), le forfait CloudFront gratuit n'acceptant pas d'en-têtes personnalisés.*

## Conséquences

- + Aucune dépendance à mettre à jour ; page de ~10 Ko
- + Résistante à l'injection de HTML par le modèle (vérifié : `<img onerror=…>` affiché comme texte)
- - Mise en forme limitée (pas de tableaux ni de liens dans les réponses)
- - La mention de confidentialité devra être mise à jour en P5 si LangFuse conserve le contenu des questions

## Références

- APPRENTISSAGE.md §36 ; [OAC pour les Function URL](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-lambda.html)
