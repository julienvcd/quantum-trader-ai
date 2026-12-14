# Déploiement (paper trading uniquement)

1. Machine toujours allumée (petit VPS ~5 €/mois, ou Mac sur secteur), Python ≥ 3.11.
2. `pip install -e .` puis `QTAI_MODE=simulation qtai paper --pair XBTEUR --interval 60 --strategy sma`.
3. Superviser avec systemd/launchd (redémarrage automatique) : l'état et le journal sont persistés dans `./state`,
   le verrou empêche deux instances.
4. Aucune clé API n'est nécessaire.

## Application « Mon robot crypto » (téléphone)

Après chaque cycle, le workflow `paper-protege` publie `app/` + `etat.json` (chiffres de SIMULATION
uniquement, aucun secret) sur un dépôt **public** servi par GitHub Pages. À faire une seule fois :

1. Créer le dépôt public vide `robot-crypto` (autre nom : variable Actions `APP_REPO=julienvcd/<nom>`).
2. Dans ce dépôt : Settings > Pages > Deploy from a branch > `main` / `(root)`.
3. Créer un jeton fin (Settings > Developer settings > Fine-grained tokens) : accès au SEUL dépôt `robot-crypto`,
   permission *Contents: Read and write*, rien d'autre.
4. Dans `quantum-trader-ai` : Settings > Secrets and variables > Actions > secret `APP_PUBLIE_TOKEN`.

Sans le secret, l'étape est ignorée. Une panne de publication ne bloque jamais la simulation.
Contrepartie assumée : qui connaît l'adresse voit les chiffres fictifs du paper trading.
