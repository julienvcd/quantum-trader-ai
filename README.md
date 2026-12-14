# QUANTUM TRADER AI : socle (phase 1)

Socle de recherche et de simulation pour Kraken Spot. **Simulation uniquement** :
aucun code d'ordre réel, aucun endpoint privé, aucune clé API requise.

**Tableau de bord du paper trading** (mis à jour toutes les 2 h, lisible sur téléphone) :
[ouvrir](https://github.com/julienvcd/quantum-trader-ai/tree/paper-state).

## Ce que contient ce socle

| Module | Rôle |
|---|---|
| `exchange/kraken_rest.py` | Client REST public (Time, SystemStatus, AssetPairs, OHLC, Trades, Ticker, Depth), limitation de débit, reprises |
| `exchange/kraken_ws.py` | Client WebSocket v2 (ticker, trade, book), reconnexion, détection de flux obsolète, budget de connexions |
| `exchange/orderbook.py` | Carnet L2 avec vérification CRC32 (algorithme officiel v2) |
| `data/storage.py` | Parquet partitionné + DuckDB, écritures atomiques, dédoublonnage |
| `data/quality.py` | Trous, doublons, non-monotonie, OHLC incohérent, valeurs aberrantes, bougie reçue avant sa clôture |
| `data/calibration.py` | Coût d'exécution réel mesuré sur le carnet (demi-spread, impact par taille d'ordre) |
| `exchange/instruments.py` | Précisions et minimums officiels (AssetPairs REST, canal instrument WS) |
| `data/bars.py` | Bougies reconstruites depuis les transactions, sans bougie inventée |
| `backtest/costs.py` | Grille de frais Kraken Pro (vérifiée le 2026-12-14), spread, slippage |
| `backtest/broker.py` | Courtier simulé en Decimal, idempotent, conservation comptable vérifiée |
| `backtest/engine.py` | Backtest sur bougies : décision à la clôture, exécution à l'ouverture suivante |
| `backtest/metrics.py` | Métriques nettes, bootstrap par blocs, Deflated Sharpe Ratio |
| `backtest/walkforward.py` | Walk-forward + holdout final réservé |
| `strategies/baselines.py` | Buy-and-hold, cash, tendance SMA avec hystérésis, momentum |
| `portfolio/` | Stratégie principale « exposition protégée » : stratégie, courtier multi-paires, backtest, paper trading, statut |
| `paper/loop.py` | Paper trading sur données Kraken réelles, état persistant, verrou mono-instance |

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Utilisation

```bash
qtai fetch-ohlc --pair XBTEUR --interval 1440      # ~720 derniers jours (limite Kraken)
qtai quality    --pair XBTEUR --interval 1440
qtai report     --pair XBTEUR --interval 1440 --out rapport.md
qtai fetch-trades --pair XBTEUR --since 2024-01-01 # historique complet, lent (1 req/s)
qtai build-bars --pair XBTEUR --interval 60
qtai record --symbols BTC/EUR ETH/EUR --book --seconds 3600 # flux brut + échantillons du carnet
qtai calibrate --notional 1000                      # spread et impact réels -> CostModel
qtai protege once                                   # un cycle de paper trading de l'exposition protégée
qtai protege run --poll 900                         # en boucle
qtai protege statut                                 # statut en français (state/statut.md, state/statut.html)
qtai paper --pair XBTEUR --interval 60 --strategy sma --n 50 --band 0.02
```

Le holdout final (`report --holdout`) ne doit être évalué qu'**une seule fois**,
quand une stratégie est figée.

Voir `KNOWN_LIMITATIONS.md` avant toute interprétation des résultats.
