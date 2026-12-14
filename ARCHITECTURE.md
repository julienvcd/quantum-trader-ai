# Architecture (socle)

Monolithe Python modulaire, pas de microservices.

```
Kraken REST/WS ──> exchange/ ──> data/storage (Parquet) ──> data/quality
                                         │
                                         v
                    strategies/ (target(history) -> [0,1])
                       │                        │
            backtest/engine + broker     paper/loop + broker
                       │
            backtest/metrics + walkforward ──> research.report
```

Principe clé : le même `SimBroker` et la même interface de stratégie servent au backtest et au paper trading,
pour éviter les divergences simulation/réel. Le futur moteur réel implémentera la même interface d'exécution.
