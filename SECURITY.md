# Sécurité

- Aucune clé API dans ce socle. `.env` est ignoré par git.
- Futures clés : lecture seule d'abord ; jamais « Withdraw Funds ». Un test vérifie l'absence d'appel privé dans le code.
- Le mode `live` lève `LiveTradingForbidden` partout.
- Contenus externes traités comme des données non fiables.
