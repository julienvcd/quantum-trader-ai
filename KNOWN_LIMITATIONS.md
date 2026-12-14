# Limitations connues

1. **Historique OHLC limité** : l'endpoint OHLC ne renvoie que les 720 dernières bougies
   (≈2 ans en journalier, 30 jours en horaire). Kraken ne fournit pas de dump historique.
   Au-delà : pagination de `/0/public/Trades` (1 req/s, des heures pour plusieurs années) via `fetch-trades`.
2. **Backtest sur bougies** : exécution à l'ouverture suivante avec spread/slippage forfaitaires.
   Pas de file d'attente, pas d'ordres limites, pas d'exécutions partielles. Ne pas présenter comme du tick par tick.
3. **Spread/slippage** forfaitaires (1 pb + 5 pb par défaut) : à remplacer par `qtai record --book` puis `qtai calibrate`
   (demi-spread médian, impact p90 pour un ordre de 1 000 €). L'impact n'est jamais extrapolé au-delà de la profondeur visible.
4. **Conversion EUR→USD** pour le palier de frais : constante 1,05 dans `CostModel`, à mettre à jour.
5. **Checksum du carnet** : implémenté selon la doc, précisions lues sur le canal officiel `instrument`.
   Testé sur l'exemple de formatage de la doc ; reste à valider contre le flux réel (`qtai record --book`).
6. **Survivorship bias** : seules les paires listées aujourd'hui sont accessibles via l'API.
7. **Fiscalité** non modélisée (résultats avant impôt).
8. Spot uniquement : pas de marge, pas de dérivés, pas de vente à découvert.
9. Reliquats (« dust ») : une vente sous l'ordermin Kraken n'est pas simulée, comme en réel.
