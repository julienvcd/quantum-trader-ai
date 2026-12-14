# Sources de données (vérifiées sur docs.kraken.com le 2026-12-14)

| Source | Endpoint | Remarques |
|---|---|---|
| OHLC | `GET https://api.kraken.com/0/public/OHLC` | intervalles 1,5,15,30,60,240,1440,10080,21600 min ; 720 entrées max ; la dernière est non engagée (retirée) |
| Transactions | `GET /0/public/Trades` | `count` ≤ 1000 ; `last` à repasser en `since` |
| Ticker | `GET /0/public/Ticker` | a/b/c = ask/bid/last |
| Carnet | `GET /0/public/Depth` | snapshot |
| Paires | `GET /0/public/AssetPairs` | `pair_decimals`, `lot_decimals`, `ordermin`, `costmin`, `status` ; `fees` obsolète depuis le 2026-09-08 |
| Temps réel | `wss://ws.kraken.com/v2` | canaux ticker (event_trigger bbo/trades), trade, book (depth 10..1000, CRC32 top 10) |

Limites : ~1 req/s conseillé en REST public ; ~150 connexions WebSocket / 10 min / IP (bannissement 10 min).

Chaque ligne stockée porte `received_time` (réception locale) en plus de l'heure de l'événement ;
une bougie n'est utilisable qu'à `close_time`.
