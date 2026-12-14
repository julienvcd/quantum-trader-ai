# Stratégies de référence

| Stratégie | Règle | Rôle |
|---|---|---|
| buy_and_hold | 100 % investi | barre minimale à battre |
| cash | 0 % | plancher |
| sma_trend(n, band) | long si close > SMA·(1+band), sort si close < SMA·(1−band) | filtre de tendance classique, hystérésis contre la rotation |
| protege_equal (principale) | par paire : SMA(50, bande 2 %) ; poids 1/N si tendance haussière, sinon cash ; rééquilibrage si écart ≥ 10 pts | réduire les drawdowns, pas chercher d'alpha |
| protege_inv_vol | idem, poids ∝ 1/volatilité 60 j | variante rapportée pour information |
| tsmom(n) | long si close > close[n bougies avant] | momentum en série temporelle |

Critère d'acceptation d'une nouvelle stratégie : battre buy-and-hold en Sharpe net hors échantillon,
avec un IC90 bootstrap de la différence qui exclut 0 et un Deflated Sharpe > 0,95.
