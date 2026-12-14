# Changelog

## 0.3.2 (2026-12-14)
- Application « Mon robot crypto » (`app/`) : écran unique pour téléphone, installable (icône, hors connexion),
  lit `etat.json` produit par `qtai.portfolio.dashboard.app_payload`. Publiée par le workflow sur un dépôt public
  GitHub Pages si le secret `APP_PUBLIE_TOKEN` existe (voir DEPLOYMENT.md). Chiffres de simulation uniquement.

## 0.3.1 (2026-12-14)
- Tableau de bord simple pour téléphone (`qtai.portfolio.dashboard`) : le README de la branche `paper-state`
  dit en une phrase ce que fait le robot, compare au simple achat, explique crypto par crypto la distance
  au seuil d'achat ou de vente, liste les derniers ordres et les alertes. Deux images SVG (courbe, seuils).
  Heures en heure de Paris. L'ancien tableau complet reste dans « Détail technique ».

## 0.3.0 (2026-12-14)
- Stratégie principale « exposition protégée » (`qtai.portfolio`) : BTC/ETH/SOL EUR, filtre SMA(50, 2 %) par paire,
  poche en cash si tendance baissière, équipondéré (retenu a priori) ou pondéré par l'inverse de la volatilité.
- Courtier multi-paires en Decimal, backtest portefeuille (taker prudent / maker optimiste), rapport
  `reports/exposition_protegee_2026-12-14.md` (IC bootstrap du drawdown, épisodes de chute, année par année).
- Paper trading `qtai protege once|run|statut` : ordres limites simulés (exécution seulement si le marché passe
  au travers du prix), bascule taker après 4 h, rattrapage via les transactions publiques, statut en français
  (statut.md, statut.html). Workflow GitHub Actions toutes les 2 h, état sur la branche `paper-state`.

## 0.2.0 (2026-12-14)
- Carnet WS : précisions lues sur le canal `instrument` avant souscription au carnet.
- `record --book` + `calibrate` : spread et impact réels pour remplacer les hypothèses de coûts.
- Courtier : minimums Kraken (ordermin, costmin, lot_decimals) appliqués en paper trading. 51 tests.

## 0.1.0 (2026-12-14)
- Socle initial : client Kraken public REST/WS, carnet CRC32, stockage Parquet/DuckDB, contrôles qualité,
  backtest Decimal net de frais, walk-forward, bootstrap, Deflated Sharpe, paper trading. 45 tests.
