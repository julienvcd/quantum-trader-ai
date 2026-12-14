# Changelog

## 0.2.0 (2026-12-14)
- Carnet WS : précisions lues sur le canal `instrument` avant souscription au carnet.
- `record --book` + `calibrate` : spread et impact réels pour remplacer les hypothèses de coûts.
- Courtier : minimums Kraken (ordermin, costmin, lot_decimals) appliqués en paper trading. 51 tests.

## 0.1.0 (2026-12-14)
- Socle initial : client Kraken public REST/WS, carnet CRC32, stockage Parquet/DuckDB, contrôles qualité,
  backtest Decimal net de frais, walk-forward, bootstrap, Deflated Sharpe, paper trading. 45 tests.
