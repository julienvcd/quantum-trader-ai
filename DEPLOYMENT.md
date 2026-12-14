# Déploiement (paper trading uniquement)

1. Machine toujours allumée (petit VPS ~5 €/mois, ou Mac sur secteur), Python ≥ 3.11.
2. `pip install -e .` puis `QTAI_MODE=simulation qtai paper --pair XBTEUR --interval 60 --strategy sma`.
3. Superviser avec systemd/launchd (redémarrage automatique) : l'état et le journal sont persistés dans `./state`,
   le verrou empêche deux instances.
4. Aucune clé API n'est nécessaire.
