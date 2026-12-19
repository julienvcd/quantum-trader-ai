# Mon robot crypto (simulation)

**Mis à jour le samedi 19 décembre à 2 h 18** (heure de Paris). Prochaine mise à jour vers 03 h 17. Si cette date a plus de 6 heures, la simulation est probablement arrêtée.

> 🧪 **Argent fictif.** Aucun ordre réel, aucune clé API. Seuls les prix publics de Kraken sont réels.

## ⚪ En ce moment : 100 % en cash, rien à faire

Les 3 cryptos sont en tendance baissière : le robot reste à l'abri en euros et attend que la tendance reparte. C'est le comportement voulu, il peut durer des semaines.

## 💶 Mon argent

*Achat simple* = si j'avais acheté les 3 cryptos le premier jour et rien touché ensuite.

| | Robot | Achat simple |
|---|---|---|
| Valeur aujourd'hui | **1 000,00 €** | 1 028,76 € |
| Gain / perte | +0,00 % | +2,88 % |
| Pire baisse | 0,0 % | −7,3 % |

Départ : 1 000,00 € le 14 décembre à 19 h 41. En euros : 1 000,00 €. Frais payés : 0,00 €.

Trop tôt pour comparer : l'écart actuel (28,76 €) vient surtout des frais payés par l'achat simple le premier jour (0,8 % par crypto) et de quelques heures de variation des prix.

![Courbe : robot contre achat simple](tableau_courbe.svg)

## 🧭 Pourquoi ? Crypto par crypto

![Distance de chaque crypto à son seuil](tableau_signaux.svg)

- **Bitcoin** : ⚪ en cash. Prix 43 370 €. Achat si le prix de clôture du jour dépasse **56 499 €** (+30,3 % par rapport à maintenant).
- **Ether** : ⚪ en cash. Prix 1 450 €. Achat si le prix de clôture du jour dépasse **1 640 €** (+13,2 % par rapport à maintenant).
- **Solana** : ⚪ en cash. Prix 55,27 €. Achat si le prix de clôture du jour dépasse **67,36 €** (+21,9 % par rapport à maintenant).

## 🧾 Derniers mouvements

Aucun ordre pour l'instant.

## 🚦 Santé

✅ Aucune alerte.

<details><summary>📖 Comment lire cette page</summary>

- **La règle** : pour chaque crypto, le robot compare le prix de clôture du jour à sa moyenne des 50 derniers jours. Au-dessus de la moyenne + 2 %, il achète ; sous la moyenne − 2 %, il revend et garde des euros. Entre les deux, il ne fait rien.
- **Le but** n'est pas de gagner plus que le marché, mais de **moins perdre pendant les grosses chutes**. Dans le backtest BTC + ETH 2016-2026 (frais compris), la pire baisse a été d'environ −56 % au lieu de −90 % pour l'achat simple.
- **« Pire baisse »** (drawdown) : de combien la valeur est tombée depuis son plus haut. C'est le chiffre à surveiller.
- **Les barres** : grises = en cash, la longueur montre la hausse nécessaire pour racheter. Vertes = investi, la longueur montre la marge avant la vente. Les barres sont plafonnées à 50 %.
- **Mettre en pause** : sur GitHub, onglet *Actions*, workflow *paper-protege*, bouton *Disable workflow*. *Enable workflow* le relance ; la simulation rattrape le temps perdu.

</details>

<details><summary>🔧 Détail technique</summary>


> **SIMULATION** : aucun ordre réel, aucune clé API. Données publiques Kraken réelles.

Mise à jour : 2026-12-19 01:18 UTC. Démarré le 2026-12-14 18:41 UTC (4.3 jours).

| | Portefeuille protégé | Buy-and-hold équipondéré |
|---|---|---|
| Valeur | 1 000,00 € | 1 028,76 € |
| Performance depuis le début | +0,00 % | +2,88 % |
| Drawdown actuel | +0,00 % | +0,00 % |
| Drawdown maximal | +0,00 % | -7,34 % |

Cash : 1 000,00 €. Frais payés : 0,00 €. Ordres exécutés : 0 (dont 0 en maker).

### Positions

| Paire | Quantité | Prix | Valeur | Poids | Cible | Tendance (SMA 50, bande 2 %) | Prochain signal |
|---|---|---|---|---|---|---|---|
| BTC/EUR | 0 | 43 369,60 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 56 499,26 € (+31,87 % vs clôture) |
| ETH/EUR | 0 | 1 449,60 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 1 640,41 € (+15,48 % vs clôture) |
| SOL/EUR | 0 | 55,27 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 67,36 € (+24,58 % vs clôture) |

Dernière décision : protege:2026-12-19 (bougie du 2026-12-18), phase done.

Rappel : quelques semaines de paper trading valident l'exécution, pas la stratégie. La protection ne se juge que pendant une vraie chute du marché.
</details>
