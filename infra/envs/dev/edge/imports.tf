# Import (ADR-0051) : l'API CreateSubscription refusait la distribution (« not eligible ») alors que la console
# l'acceptait. L'abonnement au forfait gratuit a donc été souscrit dans la console, puis IMPORTÉ dans l'état :
# Terraform le gère désormais comme s'il l'avait créé. Bloc conservé comme trace (sans effet une fois importé).
import {
  to = aws_pricingplanmanager_subscription.cloudfront[0]
  id = "arn:aws:pricingplanmanager::069295248429:subscription:sub_3KvQa8fmBfGoyoXJaftvm3ZMIWR"
}
