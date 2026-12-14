# Rapport de validation

| Étape du protocole | Statut |
|---|---|
| Tests unitaires et d'intégration (51) | ✅ verts, sans réseau (transports simulés) |
| Look-ahead : décisions passées inchangées si le futur change | ✅ testé |
| Conservation comptable (Decimal) | ✅ vérifiée à chaque backtest |
| Décision reçue deux fois / redémarrage avec position | ✅ testé |
| Mode réel interdit, aucun endpoint privé dans le code | ✅ testé |
| Backtest sur données Kraken réelles | ⏳ en cours dans un autre fil |
| Calibrage spread/impact réels | ⏳ nécessite `record --book` sur réseau ouvert |
| Paper trading ≥ 4 semaines | ○ non commencé |
| Holdout final | ○ jamais consulté |

Aucune stratégie n'est validée à ce stade.
