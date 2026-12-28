# Mon robot crypto (simulation)

**Mis à jour le lundi 28 décembre à 14 h 26** (heure de Paris). Prochaine mise à jour vers 15 h 17. Si cette date a plus de 6 heures, la simulation est probablement arrêtée.

> 🧪 **Argent fictif.** Aucun ordre réel, aucune clé API. Seuls les prix publics de Kraken sont réels.

## ⚪ En ce moment : 100 % en cash, rien à faire

Les 3 cryptos sont en tendance baissière : le robot reste à l'abri en euros et attend que la tendance reparte. C'est le comportement voulu, il peut durer des semaines.

## 💶 Mon argent

*Achat simple* = si j'avais acheté les 3 cryptos le premier jour et rien touché ensuite.

| | Robot | Achat simple |
|---|---|---|
| Valeur aujourd'hui | **1 000,00 €** | 1 042,18 € |
| Gain / perte | +0,00 % | +4,22 % |
| Pire baisse | 0,0 % | −7,3 % |

Départ : 1 000,00 € le 14 décembre à 19 h 41. En euros : 1 000,00 €. Frais payés : 0,00 €.

Le robot fait moins bien que l'achat simple de **42,18 €**. Après 14 jours, cet écart ne prouve rien : la protection se juge pendant une vraie chute.

![Courbe : robot contre achat simple](tableau_courbe.svg)

## 🧭 Pourquoi ? Crypto par crypto

![Distance de chaque crypto à son seuil](tableau_signaux.svg)

- **Bitcoin** : ⚪ en cash. Prix 45 432 €. Achat si le prix de clôture du jour dépasse **52 042 €** (+14,5 % par rapport à maintenant).
- **Ether** : ⚪ en cash. Prix 1 442 €. Achat si le prix de clôture du jour dépasse **1 534 €** (+6,4 % par rapport à maintenant).
- **Solana** : ⚪ en cash. Prix 55,22 €. Achat si le prix de clôture du jour dépasse **62,41 €** (+13,0 % par rapport à maintenant).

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

Mise à jour : 2026-12-28 13:26 UTC. Démarré le 2026-12-14 18:41 UTC (13.8 jours).

| | Portefeuille protégé | Buy-and-hold équipondéré |
|---|---|---|
| Valeur | 1 000,00 € | 1 042,18 € |
| Performance depuis le début | +0,00 % | +4,22 % |
| Drawdown actuel | +0,00 % | -4,46 % |
| Drawdown maximal | +0,00 % | -7,34 % |

Cash : 1 000,00 €. Frais payés : 0,00 €. Ordres exécutés : 0 (dont 0 en maker).

### Positions

| Paire | Quantité | Prix | Valeur | Poids | Cible | Tendance (SMA 50, bande 2 %) | Prochain signal |
|---|---|---|---|---|---|---|---|
| BTC/EUR | 0 | 45 431,90 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 52 041,52 € (+13,01 % vs clôture) |
| ETH/EUR | 0 | 1 441,76 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 1 534,15 € (+4,02 % vs clôture) |
| SOL/EUR | 0 | 55,22 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 62,41 € (+11,73 % vs clôture) |

Dernière décision : protege:2026-12-28 (bougie du 2026-12-27), phase done.

Rappel : quelques semaines de paper trading valident l'exécution, pas la stratégie. La protection ne se juge que pendant une vraie chute du marché.
</details>
