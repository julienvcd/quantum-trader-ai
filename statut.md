# Mon robot crypto (simulation)

**Mis à jour le vendredi 1 janvier à 23 h 51** (heure de Paris). Prochaine mise à jour vers 01 h 17. Si cette date a plus de 6 heures, la simulation est probablement arrêtée.

> 🧪 **Argent fictif.** Aucun ordre réel, aucune clé API. Seuls les prix publics de Kraken sont réels.

## 🟡 En ce moment : investi à 33 %, le reste en cash

Tendance haussière seulement pour : Ether. Les autres restent en cash.

## 💶 Mon argent

*Achat simple* = si j'avais acheté les 3 cryptos le premier jour et rien touché ensuite.

| | Robot | Achat simple |
|---|---|---|
| Valeur aujourd'hui | **993,58 €** | 1 056,83 € |
| Gain / perte | −0,64 % | +5,68 % |
| Pire baisse | −1,1 % | −7,3 % |

Départ : 1 000,00 € le 14 décembre à 19 h 41. En euros : 666,72 €. Frais payés : 1,33 €.

Le robot fait moins bien que l'achat simple de **63,25 €**. Après 18 jours, cet écart ne prouve rien : la protection se juge pendant une vraie chute.

![Courbe : robot contre achat simple](tableau_courbe.svg)

## 🧭 Pourquoi ? Crypto par crypto

![Distance de chaque crypto à son seuil](tableau_signaux.svg)

- **Bitcoin** : ⚪ en cash. Prix 45 203 €. Achat si le prix de clôture du jour dépasse **50 375 €** (+11,4 % par rapport à maintenant).
- **Ether** : 🟢 détenu (326,86 €). Prix 1 487 €. Vente si le prix de clôture du jour passe sous **1 444 €** (−2,9 % par rapport à maintenant).
- **Solana** : ⚪ en cash. Prix 56,07 €. Achat si le prix de clôture du jour dépasse **60,81 €** (+8,4 % par rapport à maintenant).

## 🧾 Derniers mouvements

- 1 janvier à 3 h 35 : achat de Ether pour 331,95 € (frais 1,33 €)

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

Mise à jour : 2027-01-01 22:51 UTC. Démarré le 2026-12-14 18:41 UTC (18.2 jours).

| | Portefeuille protégé | Buy-and-hold équipondéré |
|---|---|---|
| Valeur | 993,58 € | 1 056,83 € |
| Performance depuis le début | -0,64 % | +5,68 % |
| Drawdown actuel | -1,11 % | -5,15 % |
| Drawdown maximal | -1,11 % | -7,34 % |

Cash : 666,72 €. Frais payés : 1,33 €. Ordres exécutés : 1 (dont 1 en maker).

### Positions

| Paire | Quantité | Prix | Valeur | Poids | Cible | Tendance (SMA 50, bande 2 %) | Prochain signal |
|---|---|---|---|---|---|---|---|
| BTC/EUR | 0 | 45 202,60 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 50 374,88 € (+7,49 % vs clôture) |
| ETH/EUR | 0.21982375 | 1 486,90 € | 326,86 € | 32,90 % | 33,33 % | haussière (investi) | vente si clôture < 1 443,61 € (-4,84 % vs clôture) |
| SOL/EUR | 0 | 56,07 € | 0,00 € | 0,00 % | 0,00 % | baissière (cash) | achat si clôture > 60,81 € (+7,15 % vs clôture) |

Dernière décision : protege:2027-01-01 (bougie du 2026-12-31), phase done.

### Dernières exécutions simulées

| Date | Paire | Sens | Quantité | Prix | Frais | Type |
|---|---|---|---|---|---|---|
| 2027-01-01T02:35 | ETH/EUR | achat | 0.21982375 | 1 510,07 € | 1,33 € | maker |

Rappel : quelques semaines de paper trading valident l'exécution, pas la stratégie. La protection ne se juge que pendant une vraie chute du marché.
</details>
