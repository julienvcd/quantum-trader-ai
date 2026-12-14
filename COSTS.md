# Coûts

## Frais Kraken Pro Spot (vérifiés le 2026-12-14)

Sources : kraken.com/pro/fees et blog.kraken.com (« new Kraken Pro fee tiers », en vigueur depuis le 2026-07-09).
Palier = le meilleur de : volume spot 30 j (USD), volume futures 30 j, actifs sur la plateforme.

| Palier | Volume 30 j | Maker | Taker |
|---|---|---|---|
| 1 | 0 $ | 0,40 % | 0,80 % |
| 2 | 2 500 $ | 0,30 % | 0,60 % |
| 3 | 10 000 $ | 0,22 % | 0,38 % |
| 4 | 25 000 $ | 0,20 % | 0,35 % |
| ... | ... | ... | ... |

Paires stablecoin/FX : 0,20 % / 0,20 % au palier 1.

## Conséquence pour 1 000 €

- Un aller-retour taker au palier 1 coûte **1,6 %** + spread + slippage ; en maker, 0,8 % (si exécuté).
- Monter au palier 3 exige ~10 000 $ de volume par mois, soit ~10× le capital : au palier 2 cela coûte
  déjà ~6 % du capital par mois en frais. Le palier ne « s'achète » pas rentablement avec 1 000 €.
- Objectif 1 %/jour avec un aller-retour taker par jour : il faut un avantage brut d'environ **2,7 %/jour**.

## Coûts techniques

Socle actuel : 0 € (données publiques, exécution locale). Un petit VPS pour le paper trading 24/7 : ~5 €/mois.
