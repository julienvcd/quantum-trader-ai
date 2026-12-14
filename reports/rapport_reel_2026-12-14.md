# Synthèse : stratégies de référence sur données Kraken réelles (14/12/2026)

**Verdict : aucune stratégie ne satisfait le critère d'acceptation** (battre buy-and-hold en Sharpe net, hors échantillon, IC90 bootstrap excluant 0, Deflated Sharpe > 0,95). Aucun edge net démontré.

Ce qui ressort quand même :

1. **Un filtre de tendance lent (SMA 50, bande 2 %) n'ajoute pas de rendement ajusté du risque, il réduit les drawdowns.** Sur 2016-2024 : max DD -60 % contre -82 % (BTC), -70 % contre -93 % (ETH), -58 % contre -96 % (SOL), à Sharpe comparable. IC90 de la différence de Sharpe vs B&H : [-0,17 ; 0,67] BTC, [-0,41 ; 0,41] ETH, [-0,04 ; 1,11] SOL. Tous incluent 0.
2. **Sur le holdout (oct. 2024 → déc. 2026, marché baissier), il a protégé le capital** : +30 % contre -23 % (BTC), +53 % contre -39 % (ETH), -20 % contre -62 % (SOL). C'est le comportement attendu d'un filtre de tendance en marché baissier, pas une preuve d'edge : environ 20 ordres par paire, sur une seule période.
3. **L'optimisation des paramètres a dégradé les résultats.** En walk-forward 2020-2024, la sélection « meilleur Sharpe sur l'entraînement » choisit des fenêtres courtes (10-20 jours) qui sous-performent B&H, et le momentum 20 jours a même un IC90 entièrement négatif sur BTC et ETH.
4. **Les frais dominent.** Un aller-retour taker au palier 1 coûte ~1,72 %. Seules 5 % des bougies 1 h, et 8 à 16 % des bougies 4 h, bougent plus que ça. Le trading intraday est structurellement perdant à ce palier. Sur le holdout, la SMA 50 a payé ~220 € de frais sur un capital de départ de 1 000 €.
5. **1-2 % par jour est hors de portée.** Même pendant la meilleure décennie de l'histoire crypto, buy-and-hold a fait ~0,15 %/jour (BTC) à ~0,24 %/jour (ETH), et la SMA 50 ~0,16 à 0,21 %/jour. Sur le holdout, la meilleure stratégie a fait ~0,06 %/jour.

Biais et limites à garder en tête :
- **Biais du survivant** : BTC, ETH et SOL sont choisis en 2026, en sachant qu'ils ont survécu. Les résultats 2016-2017 sont dominés par une bulle (+13 500 % BTC, +244 000 % ETH).
- **Données journalières échantillonnées** (1 appel Trades par jour à minuit UTC) : les plus hauts et plus bas intrajournaliers ne sont pas connus. Validé contre l'OHLC officiel sur 720 jours (écart médian ≤ 0,08 %, max 0,96 %).
- **Tous les ordres sont simulés en taker**. Les ordres limite (0,40 %) diviseraient les frais par deux, mais l'exécution n'est pas garantie et n'est pas simulée.
- **Holdout consulté une seule fois**, ce qui est noté dans EXPERIMENTS.md. Avant de déclarer le candidat SMA 50, j'avais vu un test sur les 720 dernières bougies BTC, qui recouvrent le holdout.
- Spread et impact mesurés sur le carnet réel pendant 10 min (demi-spread médian 0,01 à 0,94 pb) : les hypothèses de 1 pb + 5 pb sont prudentes et négligeables à côté des frais.

Rapport chiffré complet ci-dessous, reproductible avec `scripts/run_real_report.py --holdout`.

---

# Rapport de recherche sur données Kraken réelles (journalier)

Coûts par ordre : frais grille palier 1 (0,80 % taker), demi-spread 0.0001, slippage 0.0005. Exécution à l'ouverture suivante.
Essais comptés pour le Deflated Sharpe : 63 (21 par paire).

## Données

Historique journalier reconstruit par échantillonnage de /0/public/Trades à minuit UTC.

| paire | jours | debut | fin | trous | jours_manquants | délai_médian_1re_transaction_s | jours_délai>1h | rendements_extrêmes |
|---|---|---|---|---|---|---|---|---|
| XBTEUR | 3996 | 2016-01-01 | 2026-12-12 | 1 | 3 | 1.0 | 5 | 1 |
| ETHEUR | 3997 | 2016-01-01 | 2026-12-12 | 1 | 2 | 2.3 | 12 | 1 |
| SOLEUR | 2004 | 2021-06-18 | 2026-12-12 | 0 | 0 | 4.5 | 1 | 1 |

### Validation contre les bougies OHLC officielles Kraken (720 derniers jours)

Écart entre le prix échantillonné et l'ouverture officielle de la bougie journalière :

| paire | jours_comparés | écart_médian_pct | écart_p99_pct | écart_max_pct |
|---|---|---|---|---|
| XBTEUR | 720 | 0.001 | 0.084 | 0.177 |
| ETHEUR | 720 | 0.048 | 0.33 | 0.47 |
| SOLEUR | 720 | 0.08 | 0.508 | 0.962 |

### Mouvement par bougie vs coût d'un aller-retour taker (1,72 %)

| paire | bougie_min | n | mouvement_médian_pct | part_bougies_>_1,72_% |
|---|---|---|---|---|
| XBTEUR | 60 | 720 | 0.33 | 5.0 % |
| XBTEUR | 240 | 720 | 0.41 | 7.9 % |
| XBTEUR | 1440 | 720 | 1.14 | 33.3 % |
| ETHEUR | 60 | 720 | 0.35 | 4.4 % |
| ETHEUR | 240 | 720 | 0.5 | 11.2 % |
| ETHEUR | 1440 | 720 | 1.66 | 49.3 % |
| SOLEUR | 60 | 720 | 0.41 | 5.6 % |
| SOLEUR | 240 | 720 | 0.63 | 16.1 % |
| SOLEUR | 1440 | 720 | 2.05 | 56.8 % |

## XBTEUR

3996 jours : recherche du 2016-01-01 au 2024-10-03, holdout du 2024-10-04 au 2026-12-12.

| famille | periode_OOS | strat_total | B&H_total | strat_sharpe | B&H_sharpe | strat_maxDD | B&H_maxDD | diff_sharpe_IC90 | P(strat>B&H) | DSR | params_choisis |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SMA tendance | 2020-05-21 → 2024-10-04 | 115.2 % | 515.1 % | 0.62 | 0.99 | -70.3 % | -73.6 % | -0.368 [-1.038 ; 0.233] | 0.152 | 0.59 | (20, 0.02), (50, 0.02), (20, 0.02), (50, 0.02) |
| Momentum | 2020-05-21 → 2024-10-04 | 26.8 % | 515.1 % | 0.34 | 0.99 | -70.8 % | -73.6 % | -0.65 [-1.24 ; -0.075] | 0.032 | 0.29 | 20, 20, 20, 20 |

Candidat fixé a priori SMA(50, 0.02) sur toute la partie recherche : total 15476.1 % (B&H 13563.2 %), Sharpe 1.41 (B&H 1.16), max DD -60.2 % (B&H -82.5 %), diff Sharpe 0.251 IC90 (-0.168, 0.673), DSR 1.00.

### Holdout (consulté une seule fois)

| strategie | rendement_total_pct | cagr_pct | sharpe | max_drawdown_pct | nb_ordres | frais_payes | exposition_moyenne_pct |
|---|---|---|---|---|---|---|---|
| buy_and_hold | -22.53 | -10.99 | -0.026 | -62.48 | 1 | 7.94 | 99.8 |
| SMA tendance (50, 0.02) (gelé) | 30.04 | 12.73 | 0.566 | -36.32 | 22 | 222.73 | 50.9 |
| Momentum 60 (gelé) | 40.84 | 16.91 | 0.679 | -31.54 | 36 | 371.85 | 54.1 |
| SMA (50, 0.02) fixé a priori | 30.04 | 12.73 | 0.566 | -36.32 | 22 | 222.73 | 50.9 |

## ETHEUR

3997 jours : recherche du 2016-01-01 au 2024-10-03, holdout du 2024-10-04 au 2026-12-12.

| famille | periode_OOS | strat_total | B&H_total | strat_sharpe | B&H_sharpe | strat_maxDD | B&H_maxDD | diff_sharpe_IC90 | P(strat>B&H) | DSR | params_choisis |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SMA tendance | 2020-05-20 → 2024-10-04 | 168.1 % | 987.7 % | 0.68 | 1.09 | -66.3 % | -77.2 % | -0.409 [-1.001 ; 0.13] | 0.095 | 0.46 | (20, 0.02), (20, 0.02), (20, 0.05), (20, 0.02) |
| Momentum | 2020-05-20 → 2024-10-04 | -5.9 % | 987.7 % | 0.27 | 1.09 | -88.5 % | -77.2 % | -0.814 [-1.403 ; -0.222] | 0.013 | 0.12 | 20, 20, 20, 20 |

Candidat fixé a priori SMA(50, 0.02) sur toute la partie recherche : total 70966.0 % (B&H 244443.6 %), Sharpe 1.39 (B&H 1.39), max DD -70.2 % (B&H -93.5 %), diff Sharpe 0.004 IC90 (-0.411, 0.411), DSR 1.00.

### Holdout (consulté une seule fois)

| strategie | rendement_total_pct | cagr_pct | sharpe | max_drawdown_pct | nb_ordres | frais_payes | exposition_moyenne_pct |
|---|---|---|---|---|---|---|---|
| buy_and_hold | -39.1 | -20.25 | 0.001 | -69.8 | 1 | 7.94 | 99.8 |
| SMA tendance (20, 0.02) (gelé) | -30.85 | -15.49 | -0.178 | -58.37 | 52 | 357.5 | 42.7 |
| Momentum 20 (gelé) | -6.63 | -3.08 | 0.131 | -55.44 | 74 | 538.2 | 44.4 |
| SMA (50, 0.02) fixé a priori | 53.28 | 21.51 | 0.676 | -38.46 | 20 | 174.02 | 46.8 |

## SOLEUR

2004 jours : recherche du 2021-06-18 au 2025-11-06, holdout du 2025-11-07 au 2026-12-12.

| famille | periode_OOS | strat_total | B&H_total | strat_sharpe | B&H_sharpe | strat_maxDD | B&H_maxDD | diff_sharpe_IC90 | P(strat>B&H) | DSR | params_choisis |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SMA tendance | 2023-08-29 → 2025-11-07 | 233.7 % | 600.1 % | 1.17 | 1.45 | -45.1 % | -62.3 % | -0.275 [-0.928 ; 0.362] | 0.23 | 0.13 | (10, 0.02), (10, 0.02), (10, 0.02), (10, 0.02) |
| Momentum | 2023-08-29 → 2025-11-07 | 402.6 % | 600.1 % | 1.42 | 1.45 | -54.7 % | -62.3 % | -0.027 [-0.704 ; 0.651] | 0.457 | 0.53 | 30, 30, 30, 30 |

Candidat fixé a priori SMA(50, 0.02) sur toute la partie recherche : total 2259.6 % (B&H 325.4 %), Sharpe 1.37 (B&H 0.83), max DD -58.0 % (B&H -96.0 %), diff Sharpe 0.539 IC90 (-0.039, 1.105), DSR 0.75.

### Holdout (consulté une seule fois)

| strategie | rendement_total_pct | cagr_pct | sharpe | max_drawdown_pct | nb_ordres | frais_payes | exposition_moyenne_pct |
|---|---|---|---|---|---|---|---|
| buy_and_hold | -62.41 | -58.96 | -1.097 | -63.71 | 1 | 7.94 | 99.5 |
| SMA tendance (10, 0.02) (gelé) | -23.25 | -21.4 | -0.532 | -37.55 | 30 | 171.84 | 39.1 |
| Momentum 30 (gelé) | -28.27 | -26.1 | -0.761 | -46.97 | 28 | 146.19 | 37.6 |
| SMA (50, 0.02) fixé a priori | -20.42 | -18.77 | -0.513 | -41.49 | 12 | 75.19 | 34.1 |

## Sensibilité aux frais (partie recherche, paramètres fixés a priori)

| paire | frais_par_ordre | strategie | rendement_total_pct | sharpe | nb_ordres | frais_payes |
|---|---|---|---|---|---|---|
| XBTEUR | 0.00 % | sma_trend_50_b0.02 | 24894.68 | 1.517 | 79 | 0.0 |
| XBTEUR | 0.00 % | tsmom_20 | 25877.87 | 1.551 | 285 | 0.0 |
| XBTEUR | 0.10 % | sma_trend_50_b0.02 | 22996.1 | 1.498 | 79 | 5619.69 |
| XBTEUR | 0.10 % | tsmom_20 | 19435.74 | 1.483 | 285 | 26402.61 |
| XBTEUR | 0.40 % | sma_trend_50_b0.02 | 18122.72 | 1.444 | 79 | 18746.49 |
| XBTEUR | 0.40 % | tsmom_20 | 8208.23 | 1.28 | 285 | 58362.63 |
| XBTEUR | 0.80 % | sma_trend_50_b0.02 | 13185.61 | 1.371 | 79 | 29523.58 |
| XBTEUR | 0.80 % | tsmom_20 | 2557.08 | 1.01 | 285 | 55358.76 |
| ETHEUR | 0.00 % | sma_trend_50_b0.02 | 118458.87 | 1.476 | 100 | 0.0 |
| ETHEUR | 0.00 % | tsmom_20 | 473793.54 | 1.632 | 307 | 0.0 |
| ETHEUR | 0.10 % | sma_trend_50_b0.02 | 107176.5 | 1.46 | 100 | 43347.3 |
| ETHEUR | 0.10 % | tsmom_20 | 348520.2 | 1.587 | 307 | 1041476.16 |
| ETHEUR | 0.40 % | sma_trend_50_b0.02 | 79372.22 | 1.412 | 100 | 137626.51 |
| ETHEUR | 0.40 % | tsmom_20 | 138693.07 | 1.449 | 307 | 2230257.67 |
| ETHEUR | 0.80 % | sma_trend_50_b0.02 | 53171.02 | 1.349 | 100 | 203060.63 |
| ETHEUR | 0.80 % | tsmom_20 | 40548.51 | 1.267 | 307 | 2023640.31 |
| SOLEUR | 0.00 % | sma_trend_50_b0.02 | 3085.54 | 1.471 | 50 | 0.0 |
| SOLEUR | 0.00 % | tsmom_20 | 1807.69 | 1.306 | 168 | 0.0 |
| SOLEUR | 0.10 % | sma_trend_50_b0.02 | 2930.18 | 1.454 | 50 | 720.43 |
| SOLEUR | 0.10 % | tsmom_20 | 1512.68 | 1.251 | 168 | 1195.82 |
| SOLEUR | 0.40 % | sma_trend_50_b0.02 | 2508.1 | 1.405 | 50 | 2595.46 |
| SOLEUR | 0.40 % | tsmom_20 | 874.23 | 1.084 | 168 | 3398.11 |
| SOLEUR | 0.80 % | sma_trend_50_b0.02 | 2035.32 | 1.339 | 50 | 4524.11 |
| SOLEUR | 0.80 % | tsmom_20 | 397.51 | 0.862 | 168 | 4451.12 |
