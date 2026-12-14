# Feuille de route

1. **Fait** : socle données publiques, qualité, backtest net de frais, walk-forward, paper trading.
2. Exécuter `report` sur les vraies données Kraken (XBTEUR, ETHEUR ; journalier et horaire reconstruit).
3. Calibrer spread/slippage avec `record` (quelques jours de flux réel).
4. Paper trading 24/7 de la meilleure référence pendant ≥ 4 semaines ; comparer au backtest.
5. Ajouter un moteur à la fois (régime, microstructure...), uniquement s'il bat la référence hors échantillon.
6. Clés Kraken **lecture seule** pour récupérer les frais réels du compte.
7. Interface web en français (FastAPI + React) une fois qu'il y a quelque chose qui mérite d'être affiché.
8. Trading réel : seulement après validation explicite, avec limites de risque configurées.
