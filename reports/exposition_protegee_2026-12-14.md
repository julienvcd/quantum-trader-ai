# Exposition crypto protégée : rapport sur données Kraken réelles

Stratégie : SMA(50) avec bande de 2 % par paire, décision journalière à la clôture (minuit UTC), exécution à l'ouverture suivante ; poche en cash quand le filtre est négatif ; rééquilibrage seulement si l'écart atteint 10 points (ou entrée/sortie complète). Capital 1 000 €. Minimums Kraken appliqués.

Exécution « taker » (prudente) : 0,80 % + demi-spread 1 pb + slippage 5 pb par ordre. « maker » (optimiste) : 0,40 % au prix d'ouverture, en supposant tous les ordres limites exécutés.

**Avertissement** : toutes ces données ont déjà été vues (le holdout a été consulté le 2026-12-14). Ce rapport est descriptif, il ne constitue pas un test hors échantillon vierge.

## A. BTC + ETH, toute la période

Paires : XBTEUR, ETHEUR. Période évaluée : 2016-03-04 → 2026-12-13.

| variante | rendement total | CAGR | Sharpe | max DD | pire 12 mois | Calmar | ordres/an | frais/an (% capital moyen) | expo moy. | ΔSharpe vs B&H [IC90] | ΔmaxDD vs B&H [IC90] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B&H (taker) | 13532 % | 57,7 % | 0.98 | -90,1 % | -86,8 % | 0.64 | 0.2 | 0,00 % | 100 % |  |  |
| protégé equal (taker) | 49407 % | 77,8 % | 1.43 | -55,8 % | -51,8 % | 1.39 | 23.6 | 7,85 % | 55 % | +0.44 [+0.07 ; +0.79] | +34 pts [+9 ; +43] |
| protégé inv_vol (taker) | 45748 % | 76,5 % | 1.46 | -53,6 % | -49,6 % | 1.43 | 25.4 | 7,95 % | 55 % | +0.48 [+0.10 ; +0.84] | +36 pts [+12 ; +45] |
| B&H (maker) | 13596 % | 57,8 % | 0.98 | -90,1 % | -86,8 % | 0.64 | 0.2 | 0,00 % | 100 % |  |  |
| protégé equal (maker) | 78473 % | 85,6 % | 1.52 | -53,2 % | -49,4 % | 1.61 | 23.3 | 3,89 % | 55 % | +0.53 [+0.17 ; +0.88] | +37 pts [+12 ; +45] |
| protégé inv_vol (maker) | 75628 % | 84,9 % | 1.56 | -51,3 % | -47,5 % | 1.65 | 25.4 | 3,95 % | 55 % | +0.58 [+0.20 ; +0.94] | +39 pts [+16 ; +48] |

Épisodes où le buy-and-hold équipondéré a chuté de plus de 30 % (8 épisodes, exécution taker) :

| pic B&H | creux B&H | jours | chute B&H | pire creux égal | variation égal | pire creux vol | variation vol |
|---|---|---|---|---|---|---|---|
| 2016-06-17 | 2016-08-03 | 47 | -45,7 % | -40,5 % | -40,5 % | -30,2 % | -30,2 % |
| 2017-06-14 | 2017-07-17 | 33 | -56,2 % | -28,8 % | -28,8 % | -25,6 % | -25,6 % |
| 2017-09-02 | 2017-09-15 | 13 | -40,7 % | -32,1 % | -32,1 % | -31,4 % | -31,4 % |
| 2018-01-15 | 2018-12-15 | 334 | -90,1 % | -41,9 % | -41,9 % | -39,8 % | -39,8 % |
| 2021-05-12 | 2021-07-21 | 70 | -53,6 % | -20,9 % | -20,9 % | -18,2 % | -18,2 % |
| 2021-11-09 | 2022-06-19 | 222 | -75,3 % | -36,1 % | -35,7 % | -36,3 % | -36,0 % |
| 2024-12-17 | 2025-04-09 | 113 | -52,1 % | -25,9 % | -25,9 % | -25,8 % | -25,8 % |
| 2025-08-14 | 2026-12-06 | 479 | -66,7 % | -32,5 % | -13,6 % | -30,8 % | -12,5 % |

## B. BTC + ETH, partie recherche seule (jusqu'au 2024-10-03)

Paires : XBTEUR, ETHEUR. Période évaluée : 2016-03-04 → 2024-10-04.

| variante | rendement total | CAGR | Sharpe | max DD | pire 12 mois | Calmar | ordres/an | frais/an (% capital moyen) | expo moy. | ΔSharpe vs B&H [IC90] | ΔmaxDD vs B&H [IC90] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B&H (taker) | 19487 % | 84,8 % | 1.17 | -90,1 % | -86,8 % | 0.94 | 0.2 | 0,00 % | 100 % |  |  |
| protégé equal (taker) | 32913 % | 96,4 % | 1.56 | -55,8 % | -51,8 % | 1.73 | 24.6 | 8,36 % | 56 % | +0.38 [-0.01 ; +0.79] | +34 pts [+7 ; +40] |
| protégé inv_vol (taker) | 31954 % | 95,7 % | 1.60 | -53,6 % | -49,6 % | 1.78 | 26.4 | 8,35 % | 57 % | +0.43 [+0.02 ; +0.85] | +36 pts [+10 ; +43] |
| B&H (maker) | 19580 % | 84,9 % | 1.17 | -90,1 % | -86,8 % | 0.94 | 0.2 | 0,00 % | 100 % |  |  |
| protégé equal (maker) | 47541 % | 105,0 % | 1.64 | -53,2 % | -49,4 % | 1.97 | 24.0 | 4,16 % | 56 % | +0.47 [+0.08 ; +0.87] | +37 pts [+10 ; +43] |
| protégé inv_vol (maker) | 48020 % | 105,2 % | 1.70 | -51,3 % | -47,5 % | 2.05 | 26.4 | 4,18 % | 57 % | +0.53 [+0.11 ; +0.94] | +39 pts [+13 ; +45] |

Épisodes où le buy-and-hold équipondéré a chuté de plus de 30 % (6 épisodes, exécution taker) :

| pic B&H | creux B&H | jours | chute B&H | pire creux égal | variation égal | pire creux vol | variation vol |
|---|---|---|---|---|---|---|---|
| 2016-06-17 | 2016-08-03 | 47 | -45,7 % | -40,5 % | -40,5 % | -30,2 % | -30,2 % |
| 2017-06-14 | 2017-07-17 | 33 | -56,2 % | -28,8 % | -28,8 % | -25,6 % | -25,6 % |
| 2017-09-02 | 2017-09-15 | 13 | -40,7 % | -32,1 % | -32,1 % | -31,4 % | -31,4 % |
| 2018-01-15 | 2018-12-15 | 334 | -90,1 % | -41,9 % | -41,9 % | -39,8 % | -39,8 % |
| 2021-05-12 | 2021-07-21 | 70 | -53,6 % | -20,9 % | -20,9 % | -18,2 % | -18,2 % |
| 2021-11-09 | 2022-06-19 | 222 | -75,3 % | -36,1 % | -35,7 % | -36,3 % | -36,0 % |

## C. BTC + ETH, après la partie recherche (depuis le 2024-10-03, déjà vue)

Paires : XBTEUR, ETHEUR. Période évaluée : 2024-10-04 → 2026-12-13.

| variante | rendement total | CAGR | Sharpe | max DD | pire 12 mois | Calmar | ordres/an | frais/an (% capital moyen) | expo moy. | ΔSharpe vs B&H [IC90] | ΔmaxDD vs B&H [IC90] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B&H (taker) | -29 % | -14,3 % | -0.03 | -65,7 % | -53,5 % | -0.22 | 0.9 | 0,29 % | 100 % |  |  |
| protégé equal (taker) | 47 % | 19,3 % | 0.73 | -32,5 % | -29,4 % | 0.59 | 21.0 | 7,46 % | 49 % | +0.76 [-0.22 ; +1.70] | +33 pts [+9 ; +57] |
| protégé inv_vol (taker) | 40 % | 16,5 % | 0.67 | -30,8 % | -28,2 % | 0.54 | 21.9 | 7,66 % | 49 % | +0.70 [-0.26 ; +1.62] | +35 pts [+10 ; +57] |
| B&H (maker) | -28 % | -14,1 % | -0.03 | -65,7 % | -53,5 % | -0.21 | 0.9 | 0,15 % | 100 % |  |  |
| protégé equal (maker) | 62 % | 24,7 % | 0.87 | -30,5 % | -26,4 % | 0.81 | 21.0 | 3,70 % | 49 % | +0.89 [-0.04 ; +1.82] | +35 pts [+11 ; +59] |
| protégé inv_vol (maker) | 55 % | 22,1 % | 0.83 | -28,6 % | -25,1 % | 0.77 | 21.9 | 3,80 % | 49 % | +0.86 [-0.08 ; +1.75] | +37 pts [+12 ; +59] |

Épisodes où le buy-and-hold équipondéré a chuté de plus de 30 % (2 épisodes, exécution taker) :

| pic B&H | creux B&H | jours | chute B&H | pire creux égal | variation égal | pire creux vol | variation vol |
|---|---|---|---|---|---|---|---|
| 2024-12-17 | 2025-04-09 | 113 | -47,5 % | -26,1 % | -26,1 % | -25,9 % | -25,9 % |
| 2025-10-07 | 2026-12-06 | 425 | -65,7 % | -27,6 % | -7,3 % | -26,3 % | -6,9 % |

## D. BTC + ETH + SOL (depuis l'arrivée de SOL)

Paires : XBTEUR, ETHEUR, SOLEUR. Période évaluée : 2021-08-20 → 2026-12-13.

| variante | rendement total | CAGR | Sharpe | max DD | pire 12 mois | Calmar | ordres/an | frais/an (% capital moyen) | expo moy. | ΔSharpe vs B&H [IC90] | ΔmaxDD vs B&H [IC90] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B&H (taker) | -19 % | -3,9 % | 0.26 | -85,3 % | -83,8 % | -0.05 | 0.6 | 0,12 % | 100 % |  |  |
| protégé equal (taker) | 260 % | 27,2 % | 0.81 | -50,6 % | -49,6 % | 0.54 | 34.8 | 8,19 % | 49 % | +0.55 [-0.02 ; +1.10] | +35 pts [+13 ; +51] |
| protégé inv_vol (taker) | 160 % | 19,7 % | 0.68 | -50,7 % | -50,0 % | 0.39 | 35.5 | 8,32 % | 50 % | +0.41 [-0.15 ; +0.97] | +35 pts [+14 ; +52] |
| B&H (maker) | -18 % | -3,8 % | 0.27 | -85,4 % | -83,8 % | -0.04 | 0.6 | 0,06 % | 100 % |  |  |
| protégé equal (maker) | 371 % | 33,8 % | 0.94 | -47,0 % | -46,3 % | 0.72 | 34.8 | 4,06 % | 49 % | +0.68 [+0.13 ; +1.22] | +38 pts [+17 ; +54] |
| protégé inv_vol (maker) | 239 % | 25,8 % | 0.82 | -47,1 % | -46,6 % | 0.55 | 35.5 | 4,13 % | 50 % | +0.55 [+0.01 ; +1.10] | +38 pts [+18 ; +55] |

Épisodes où le buy-and-hold équipondéré a chuté de plus de 30 % (2 épisodes, exécution taker) :

| pic B&H | creux B&H | jours | chute B&H | pire creux égal | variation égal | pire creux vol | variation vol |
|---|---|---|---|---|---|---|---|
| 2021-11-09 | 2023-01-01 | 418 | -85,3 % | -49,9 % | -49,9 % | -50,3 % | -50,3 % |
| 2025-01-19 | 2026-12-06 | 686 | -70,6 % | -38,2 % | -1,3 % | -34,5 % | -2,3 % |

## Deflated Sharpe (protégé équipondéré, taker)

Probabilité que le vrai Sharpe soit positif après correction pour 65 essais. Attention : ce n'est PAS un test contre le buy-and-hold, et SMA(50, 2 %) a été choisie après avoir vu ces données.

| période | DSR (65 essais) |
|---|---|
| A. BTC + ETH, toute la période | 0.94 |
| B. BTC + ETH, partie recherche seule (jusqu'au 2024-10-03) | 0.96 |
| C. BTC + ETH, après la partie recherche (depuis le 2024-10-03, déjà vue) | 0.36 |
| D. BTC + ETH + SOL (depuis l'arrivée de SOL) | 0.36 |

## Année par année (BTC + ETH, taker)

| année | B&H (taker) | max DD B&H | protégé equal (taker) | max DD protégé |
|---|---|---|---|---|
| 2016 | 63 % | -46 % | 32 % | -47 % |
| 2017 | 2846 % | -56 % | 1725 % | -36 % |
| 2018 | -76 % | -90 % | -18 % | -45 % |
| 2019 | 32 % | -55 % | 20 % | -50 % |
| 2020 | 337 % | -59 % | 273 % | -29 % |
| 2021 | 272 % | -54 % | 232 % | -23 % |
| 2022 | -65 % | -69 % | -35 % | -35 % |
| 2023 | 100 % | -23 % | 66 % | -22 % |
| 2024 | 77 % | -40 % | 37 % | -36 % |
| 2025 | -19 % | -50 % | 5 % | -20 % |
| 2026 | -44 % | -55 % | 8 % | -21 % |

## Combien de temps de paper trading serait significatif ?

- Le portefeuille protégé passe en moyenne **24 ordres par an** (toutes paires). Trois mois de paper trading donnent donc environ 6 ordres : assez pour valider l'exécution (ordres limites exécutés ou non, frais réels, minimums, robustesse aux pannes), pas pour juger la stratégie.
- La protection ne se juge que pendant une vraie chute. Sur 10.8 ans, le buy-and-hold BTC+ETH a connu 8 chutes de plus de 30 %, soit une tous les 1.3 ans environ. Un paper trading de quelques mois a de bonnes chances de n'en contenir aucune.
- Le paper trading ne peut donc pas confirmer la protection : il confirme que le système fait en conditions réelles ce que fait le backtest. La preuve de la protection reste historique, avec un petit nombre d'épisodes.

## Lecture critique (rédigée à la main, 2026-12-14)

- **Ce que montrent les données** : sur BTC+ETH 2016-2026, le filtre ramène le pire creux d'environ -90 % à environ -56 %
  (IC90 de la réduction : +9 à +43 points), et le pire creux a été réduit dans les 8 chutes de plus de 30 %.
  Le Sharpe est aussi meilleur sur la période complète, mais cette amélioration vient surtout des marchés baissiers
  (2018, 2022, 2025-2026). Les années haussières (2016, 2017, 2019, 2023, 2024), la stratégie gagne nettement moins.
- **Ce qu'elles ne montrent pas** : « protégé » ne veut pas dire « sans perte ». Le creux maximal reste d'environ -50 %
  dans toutes les variantes. La réduction de -2 % dans une chute rapide n'est pas garantie : l'épisode de 2016 n'a été
  amorti que de 5 points (-40,5 % contre -45,7 %).
- **Biais** : SMA(50, 2 %) a été choisie après avoir vu ces données, le holdout a déjà été consulté, et le DSR des
  périodes récentes (0,36) est faible. Le critère d'acceptation du projet (battre le buy-and-hold hors échantillon,
  IC excluant 0, DSR > 0,95) n'est **pas** rempli de façon vierge : il n'existe plus d'échantillon vierge.
- **Coût** : environ 24 ordres par an. Les frais représentent ~8 % du capital moyen par an en taker et ~4 % en maker.
  La part d'ordres limites réellement exécutés est donc le premier paramètre à mesurer en paper trading.
- **Choix de pondération** : la règle déclarée a priori (EXPERIMENTS.md) garde l'équipondéré. Sur la partie recherche,
  la pondération par volatilité ne fait pas nettement mieux (creux -53,6 % contre -55,8 %, Sharpe 1,60 contre 1,56),
  et elle fait moins bien avec SOL.
