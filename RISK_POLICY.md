# Politique de risque (socle)

- Spot uniquement, exposition ∈ [0, 1] du capital, sans levier ni vente à découvert (contrôlé dans le courtier).
- Toute cotation obsolète (> 10 s) ou croisée (bid ≥ ask) bloque la décision en paper trading.
- Une décision n'est exécutée qu'une fois (identifiant de décision).
- La conservation comptable est vérifiée à la fin de chaque backtest ; toute divergence lève une erreur.

## Recommandation ouverte (à décider par Julien)

Le cahier des charges exclut un plafond de drawdown entraînant l'arrêt. Avant tout passage en réel avec
levier, je recommande au minimum une limite **configurable par l'utilisateur** et active par défaut en réel :
un levier mal calibré peut liquider le compte en une séance, ce qui rend toute « récupération » impossible.
