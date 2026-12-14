# Stratégies de référence

| Stratégie | Règle | Rôle |
|---|---|---|
| buy_and_hold | 100 % investi | barre minimale à battre |
| cash | 0 % | plancher |
| sma_trend(n, band) | long si close > SMA·(1+band), sort si close < SMA·(1−band) | filtre de tendance classique, hystérésis contre la rotation |
| tsmom(n) | long si close > close[n bougies avant] | momentum en série temporelle |

Critère d'acceptation d'une nouvelle stratégie : battre buy-and-hold en Sharpe net hors échantillon,
avec un IC90 bootstrap de la différence qui exclut 0 et un Deflated Sharpe > 0,95.
