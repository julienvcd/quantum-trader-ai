# Journal des expériences

Noter ici chaque exécution de `report`, les paramètres testés et **chaque consultation du holdout**.

| Date | Données | Essais | Holdout consulté ? | Conclusion |
|---|---|---|---|---|
| 2026-12-14 | synthétiques (tests du pipeline uniquement) | 21 | non | pipeline fonctionnel ; aucun résultat de marché |
| 2026-12-14 | Kraken réel, journalier échantillonné via Trades : BTC/EUR et ETH/EUR 2016-01-01→2026-12-12, SOL/EUR 2021-06-18→2026-12-12 | 63 (21 × 3 paires) | non | walk-forward 2020-2024 : aucune stratégie ne bat buy-and-hold en Sharpe net ; DSR max 0,59 |
| 2026-12-14 | idem ; déclaration AVANT holdout : candidats gelés = sélection walk-forward sur toute la partie recherche (SMA et momentum) + SMA(50, 2 %) fixée a priori | 63 | oui, 1re et unique consultation | voir rapport_reel.md. Biais déclaré : un rapport de test sur les 720 dernières bougies BTC (recouvrant le holdout) avait été vu avant de fixer le candidat SMA(50, 2 %) |
