# Réponse aux incidents (socle)

| Incident | Comportement actuel |
|---|---|
| Kraken indisponible / 5xx / rate limit | reprises avec backoff, puis erreur journalisée ; la boucle paper continue |
| Flux WS muet > 30 s | reconnexion automatique, budget de 100 connexions / 10 min |
| Checksum du carnet faux | carnet effacé et re-souscrit |
| Cotation obsolète ou croisée | décision ignorée et journalisée |
| Divergence comptable | `AccountingError`, arrêt du backtest (jamais de correction silencieuse) |
| Deux instances paper | la seconde refuse de démarrer |
