# Journal des expériences

Noter ici chaque exécution de `report`, les paramètres testés et **chaque consultation du holdout**.

| Date | Données | Essais | Holdout consulté ? | Conclusion |
|---|---|---|---|---|
| 2026-12-14 | synthétiques (tests du pipeline uniquement) | 21 | non | pipeline fonctionnel ; aucun résultat de marché |
| 2026-12-14 | Kraken réel, journalier échantillonné via Trades : BTC/EUR et ETH/EUR 2016-01-01→2026-12-12, SOL/EUR 2021-06-18→2026-12-12 | 63 (21 × 3 paires) | non | walk-forward 2020-2024 : aucune stratégie ne bat buy-and-hold en Sharpe net ; DSR max 0,59 |
| 2026-12-14 | idem ; déclaration AVANT holdout : candidats gelés = sélection walk-forward sur toute la partie recherche (SMA et momentum) + SMA(50, 2 %) fixée a priori | 63 | oui, 1re et unique consultation | voir rapport_reel.md. Biais déclaré : un rapport de test sur les 720 dernières bougies BTC (recouvrant le holdout) avait été vu avant de fixer le candidat SMA(50, 2 %) |
| 2026-12-14 | idem (BTC/ETH/SOL EUR journalier échantillonné) | 2 (équipondéré, pondéré volatilité) | **non vierge** : toute la période, holdout compris, a déjà été vue | Déclaration AVANT exécution : objectif = réduire le drawdown, pas l'alpha. Portefeuille « exposition protégée » : SMA(50, 2 %) par paire, poche cash quand le filtre est négatif. Variante retenue a priori = **équipondérée** (moins de paramètres) ; la pondération inverse de la volatilité (60 j) est rapportée pour information et ne la remplace que si elle fait nettement mieux en drawdown ET en Sharpe sur 2016-2024 (partie recherche). Seuil de rééquilibrage fixé a priori à 10 points. Résultats : voir reports/exposition_protegee_2026-12-14.md |
| 2026-12-14 | idem | 2 | non vierge | Résultat : équipondéré conservé (règle a priori). BTC+ETH taker : max DD -56 % contre -90 % pour le B&H (IC90 de la réduction +9 à +43 pts), Sharpe 1,43 contre 0,98 (IC90 +0,07 à +0,79), ~24 ordres/an, frais ~8 %/an du capital. Gains concentrés sur les marchés baissiers. DSR 0,94 sur la période complète, 0,36 depuis 2024-10 |
