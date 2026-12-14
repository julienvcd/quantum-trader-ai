"""Tableau de bord simple du paper trading protégé, pensé pour un téléphone.

Écrit dans le dossier d'état :
- le Markdown retourné (copié en README.md sur la branche `paper-state`, donc affiché
  directement par GitHub, y compris dans l'application mobile) ;
- tableau_courbe.svg : valeur du robot contre « tout acheter le premier jour » ;
- tableau_signaux.svg : distance de chaque crypto à son seuil d'achat ou de vente.

Tout est calculé à partir de l'état existant : aucune donnée inventée, un manque reste affiché « n.d. ».
"""
from __future__ import annotations

import html
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

PARIS = ZoneInfo("Europe/Paris")
NOMS = {"XBTEUR": "Bitcoin", "ETHEUR": "Ether", "SOLEUR": "Solana"}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
CRON_MINUTE = 17  # .github/workflows/paper-protege.yml : "17 */2 * * *"

# Couleurs lisibles sur fond clair comme sombre (le SVG est affiché en image par GitHub).
C_ROBOT, C_BH, C_TXT, C_GRID, C_OK, C_WAIT = "#2f80ed", "#e8772e", "#8a8a8a", "#8a8a8a55", "#27ae60", "#9b9b9b"


def _eur(x: float, dec: int = 2) -> str:
    return f"{x:,.{dec}f}\u202f€".replace(",", "\u202f").replace(".", ",")


def _pc(x: float, sign: bool = True, dec: int = 1) -> str:
    return (f"{100 * x:+.{dec}f}\u202f%" if sign else f"{100 * x:.{dec}f}\u202f%").replace(".", ",").replace("-", "−")


def _date_fr(ts: pd.Timestamp, jour: bool = True) -> str:
    t = ts.tz_convert(PARIS) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(PARIS)
    base = f"{t.day}\u00a0{MOIS[t.month - 1]} à {t.hour}\u00a0h\u00a0{t.minute:02d}"
    return f"{JOURS[t.weekday()]} {base}" if jour else base


def _prochaine_maj(ts: pd.Timestamp) -> pd.Timestamp:
    t = ts.tz_convert("UTC").floor("h").replace(minute=CRON_MINUTE)
    while t <= ts or t.hour % 2:
        t += pd.Timedelta(hours=1)
    return t


def _distance(r: dict) -> float | None:
    """Variation du prix actuel nécessaire pour toucher le seuil (achat si en cash, vente si investi)."""
    seuil = r.get("seuil_vente") if r["investi"] else r.get("seuil_achat")
    if seuil is None or not r.get("px"):
        return None
    return seuil / r["px"] - 1


def _phrase(s: dict) -> tuple[str, str]:
    inv = [r for r in s["positions"] if r["investi"]]
    n = len(s["positions"])
    part = 1 - s["cash"] / s["equity"] if s["equity"] else 0.0
    if not inv:
        return ("⚪", "100 % en cash, rien à faire",
                f"Les {n} cryptos sont en tendance baissière : le robot reste à l'abri en euros et attend que la tendance reparte. "
                "C'est le comportement voulu, il peut durer des semaines.")
    noms = ", ".join(NOMS.get(r["code"], r["paire"]) for r in inv)
    if len(inv) == n:
        return "🟢", f"investi à {_pc(part, False, 0)}", f"Les {n} cryptos sont en tendance haussière : le robot les détient ({noms})."
    return "🟡", f"investi à {_pc(part, False, 0)}, le reste en cash", f"Tendance haussière seulement pour : {noms}. Les autres restent en cash."


def _verdict(s: dict) -> str:
    diff = s["equity"] - s["bh"]
    if abs(diff) < 0.005:
        cmp_ = "Le robot et l'achat simple sont à égalité."
    else:
        cmp_ = f"Le robot fait {'mieux' if diff > 0 else 'moins bien'} que l'achat simple de **{_eur(abs(diff))}**."
    if s["jours"] < 7:
        return (f"Trop tôt pour comparer : l'écart actuel ({_eur(abs(diff))}) vient surtout des frais payés par l'achat simple "
                "le premier jour (0,8 % par crypto) et de quelques heures de variation des prix.")
    if s["jours"] < 90:
        cmp_ += f" Après {s['jours']:.0f} jour{'s' if s['jours'] >= 2 else ''}, cet écart ne prouve rien : la protection se juge pendant une vraie chute."
    return cmp_


def svg_courbe(s: dict) -> str:
    eq = s["series"]
    w, h, pl, pr, pt, pb = 360, 210, 62, 8, 30, 24
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="system-ui,sans-serif" font-size="13">'
    leg = (f'<rect x="{pl}" y="8" width="14" height="4" fill="{C_ROBOT}"/><text x="{pl + 20}" y="14" fill="{C_TXT}">Robot</text>'
           f'<rect x="{pl + 80}" y="8" width="14" height="4" fill="{C_BH}"/>'
           f'<text x="{pl + 100}" y="14" fill="{C_TXT}">Achat simple</text>')
    if len(eq) < 2:
        return (head + leg + f'<text x="{w / 2}" y="{h / 2}" fill="{C_TXT}" text-anchor="middle">'
                "La courbe apparaîtra après</text>"
                f'<text x="{w / 2}" y="{h / 2 + 18}" fill="{C_TXT}" text-anchor="middle">quelques mises à jour.</text></svg>')
    e, b = eq["equity"].astype(float).tolist(), eq["bh_equity"].astype(float).tolist()
    lo, hi = min(e + b + [s["init"]]), max(e + b + [s["init"]])
    pad = max((hi - lo) * 0.1, s["init"] * 0.01)
    lo, hi = lo - pad, hi + pad
    n = len(e)
    x = (lambda i: pl + (w - pl - pr) * i / (n - 1))
    y = (lambda v: pt + (h - pt - pb) * (1 - (v - lo) / (hi - lo)))
    out = [head, leg]
    for k in range(4):
        v = lo + (hi - lo) * k / 3
        out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{C_GRID}" stroke-width="0.5"/>'
                   f'<text x="{pl - 6}" y="{y(v) + 4:.1f}" fill="{C_TXT}" text-anchor="end">{_eur(v, 0)}</text>')
    out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(s["init"]):.1f}" y2="{y(s["init"]):.1f}" stroke="{C_TXT}" stroke-dasharray="4 4"/>')
    ts = eq["ts"]
    for i, anchor in ((0, "start"), (n - 1, "end")):
        t = pd.Timestamp(ts.iloc[i]).tz_convert(PARIS)
        out.append(f'<text x="{x(i):.1f}" y="{h - 8}" fill="{C_TXT}" text-anchor="{anchor}">{t.day} {MOIS_COURT[t.month - 1]}</text>')
    for col, ser in ((C_BH, b), (C_ROBOT, e)):
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(ser))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5" stroke-linejoin="round"/>')
        out.append(f'<circle cx="{x(n - 1):.1f}" cy="{y(ser[-1]):.1f}" r="4" fill="{col}"/>')
    return "".join(out) + "</svg>"


def svg_signaux(s: dict, echelle: float = 0.5) -> str:
    """Une barre par crypto : longueur = écart au seuil (plafonnée à 50 %)."""
    rows = s["positions"]
    w, lh, pl = 360, 50, 64
    h = 16 + lh * len(rows)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="system-ui,sans-serif" font-size="13">']
    for k, r in enumerate(rows):
        y0 = 12 + k * lh
        d = _distance(r)
        col = C_OK if r["investi"] else C_WAIT
        out.append(f'<text x="0" y="{y0 + 17}" fill="{C_TXT}" font-weight="600">{html.escape(NOMS.get(r["code"], r["paire"]))}</text>')
        out.append(f'<rect x="{pl}" y="{y0 + 4}" width="{w - pl - 10}" height="18" rx="9" fill="{C_GRID}" opacity="0.35"/>')
        if d is None:
            lab = "seuil inconnu (n.d.)"
        else:
            frac = min(abs(d) / echelle, 1.0)
            out.append(f'<rect x="{pl}" y="{y0 + 4}" width="{max((w - pl - 10) * frac, 18):.1f}" height="18" rx="9" fill="{col}"/>')
            lab = (f"investi · marge {_pc(d)} avant vente" if r["investi"]
                   else f"en cash · {_pc(d)} pour acheter")
        out.append(f'<text x="{pl}" y="{y0 + 42}" fill="{C_TXT}">{lab}</text>')
    return "".join(out) + "</svg>"


def _sans_titre(md: str) -> str:
    lignes = md.splitlines()
    if lignes and lignes[0].startswith("# "):
        lignes = lignes[1:]
    return "\n".join(("###" + l[2:]) if l.startswith("## ") else l for l in lignes)


def render_dashboard(s: dict, alerts: list[dict], details_md: str) -> str:
    icone, titre, explication = _phrase(s)
    maj = pd.Timestamp(s["maj"])
    maj = maj if maj.tzinfo else maj.tz_localize("UTC")
    prochaine = _prochaine_maj(maj)
    L = ["# Mon robot crypto (simulation)", "",
         f"**Mis à jour le {_date_fr(maj)}** (heure de Paris). Prochaine mise à jour vers {prochaine.tz_convert(PARIS):%H}\u00a0h\u00a0"
         f"{prochaine.tz_convert(PARIS):%M}. Si cette date a plus de 6 heures, la simulation est probablement arrêtée.", "",
         "> 🧪 **Argent fictif.** Aucun ordre réel, aucune clé API. Seuls les prix publics de Kraken sont réels.", "",
         f"## {icone} En ce moment : {titre}", "", explication, "",
         "## 💶 Mon argent", "",
         "*Achat simple* = si j'avais acheté les 3 cryptos le premier jour et rien touché ensuite.", "",
         "| | Robot | Achat simple |", "|---|---|---|",
         f"| Valeur aujourd'hui | **{_eur(s['equity'])}** | {_eur(s['bh'])} |",
         f"| Gain / perte | {_pc(s['perf'], dec=2)} | {_pc(s['perf_bh'], dec=2)} |",
         f"| Pire baisse | {_pc(s['mdd'], False)} | {_pc(s['mdd_bh'], False)} |", "",
         f"Départ : {_eur(s['init'])} le {_date_fr(pd.Timestamp(s['debut']), jour=False)}. "
         f"En euros : {_eur(s['cash'])}. Frais payés : {_eur(s['frais'])}.", "",
         _verdict(s), "",
         "![Courbe : robot contre achat simple](tableau_courbe.svg)", "",
         "## 🧭 Pourquoi ? Crypto par crypto", "",
         "![Distance de chaque crypto à son seuil](tableau_signaux.svg)", ""]
    for r in s["positions"]:
        nom = NOMS.get(r["code"], r["paire"])
        d = _distance(r)
        if r["investi"]:
            seuil = r.get("seuil_vente")
            regle = (f"vente si le prix de clôture du jour passe sous **{_eur(seuil, 0)}** ({_pc(d)} par rapport à maintenant)"
                     if d is not None else "seuil de vente n.d.")
            L.append(f"- **{nom}** : 🟢 détenu ({_eur(r['val'])}). Prix {_eur(r['px'], 0 if r['px'] > 1000 else 2)}. {regle[0].upper() + regle[1:]}.")
        else:
            seuil = r.get("seuil_achat")
            regle = (f"achat si le prix de clôture du jour dépasse **{_eur(seuil, 0 if seuil > 1000 else 2)}** "
                     f"({_pc(d)} par rapport à maintenant)" if d is not None else "seuil d'achat n.d.")
            L.append(f"- **{nom}** : ⚪ en cash. Prix {_eur(r['px'], 0 if r['px'] > 1000 else 2)}. {regle[0].upper() + regle[1:]}.")
    L += ["", "## 🧾 Derniers mouvements", ""]
    if s["pending"]:
        for o in s["pending"]:
            L.append(f"- ⏳ En attente : {'achat' if o['side'] == 'buy' else 'vente'} de {o['qty']} "
                     f"{NOMS.get(o['pair'], o['pair'])} à {_eur(float(o['limit']), 2)} maximum")
    if s["fills"]:
        for f in reversed(s["fills"][-5:]):
            L.append(f"- {_date_fr(pd.Timestamp(f['ts']), jour=False)} : {'achat' if f['side'] == 'buy' else 'vente'} de "
                     f"{NOMS.get(f['pair'], f['pair'])} pour {_eur(float(f['qty']) * float(f['price']))} "
                     f"(frais {_eur(float(f['fee']))})")
    if not s["pending"] and not s["fills"]:
        L.append("Aucun ordre pour l'instant.")
    L += ["", "## 🚦 Santé", ""]
    if alerts:
        L += ["⚠️ Alertes récentes :", ""] + [f"- {_date_fr(pd.Timestamp(a['ts']), jour=False)} : {a.get('message') or a.get('erreur')}"
                                                for a in alerts]
    else:
        L.append("✅ Aucune alerte.")
    L += ["", "<details><summary>📖 Comment lire cette page</summary>", "",
          "- **La règle** : pour chaque crypto, le robot compare le prix de clôture du jour à sa moyenne des 50 derniers jours. "
          "Au-dessus de la moyenne + 2 %, il achète ; sous la moyenne − 2 %, il revend et garde des euros. Entre les deux, il ne fait rien.",
          "- **Le but** n'est pas de gagner plus que le marché, mais de **moins perdre pendant les grosses chutes**. "
          "Dans le backtest BTC + ETH 2016-2026 (frais compris), la pire baisse a été d'environ −56 % au lieu de −90 % pour l'achat simple.",
          "- **« Pire baisse »** (drawdown) : de combien la valeur est tombée depuis son plus haut. C'est le chiffre à surveiller.",
          "- **Les barres** : grises = en cash, la longueur montre la hausse nécessaire pour racheter. Vertes = investi, la longueur montre la marge avant la vente. Les barres sont plafonnées à 50 %.",
          "- **Mettre en pause** : sur GitHub, onglet *Actions*, workflow *paper-protege*, bouton *Disable workflow*. *Enable workflow* le relance ; la simulation rattrape le temps perdu.",
          "", "</details>", "",
          "<details><summary>🔧 Détail technique</summary>", "", _sans_titre(details_md), "</details>", ""]
    return "\n".join(L)


def write_dashboard(s: dict, alerts: list[dict], details_md: str, state_dir: Path) -> str:
    Path(state_dir, "tableau_courbe.svg").write_text(svg_courbe(s))
    Path(state_dir, "tableau_signaux.svg").write_text(svg_signaux(s))
    import json
    Path(state_dir, "etat_app.json").write_text(json.dumps(app_payload(s, alerts), ensure_ascii=False, indent=1))
    return render_dashboard(s, alerts, details_md)


def app_payload(s: dict, alerts: list[dict], max_points: int = 400) -> dict:
    """Données de l'application (etat_app.json) : uniquement des chiffres de SIMULATION, aucun secret,
    aucune donnée inventée (None si une valeur manque)."""
    eq = s["series"]
    step = max(1, -(-len(eq) // max_points))
    pts = eq.iloc[::step]
    if len(eq) and pts.index[-1] != eq.index[-1]:
        pts = pd.concat([pts, eq.iloc[[-1]]])
    icone, titre, explication = _phrase(s)
    maj = pd.Timestamp(s["maj"])
    maj = maj if maj.tzinfo else maj.tz_localize("UTC")
    return {
        "version": 1, "mode": "simulation",
        "maj": maj.isoformat(), "prochaine_maj": _prochaine_maj(maj).isoformat(),
        "debut": pd.Timestamp(s["debut"]).isoformat(), "jours": round(s["jours"], 2),
        "etat": {"code": {"⚪": "cash", "🟢": "investi", "🟡": "partiel"}[icone], "titre": titre, "explication": explication},
        "verdict": _verdict(s).replace("**", ""),
        "capital_initial": s["init"], "robot": round(s["equity"], 2), "achat_simple": round(s["bh"], 2),
        "perf": s["perf"], "perf_achat_simple": s["perf_bh"], "pire_baisse": s["mdd"], "pire_baisse_achat_simple": s["mdd_bh"],
        "baisse_actuelle": s["dd"], "cash": round(s["cash"], 2), "frais": round(s["frais"], 2), "n_ordres": s["n_ordres"],
        "cryptos": [{"code": r["code"], "nom": NOMS.get(r["code"], r["paire"]), "investi": bool(r["investi"]), "prix": r["px"],
                     "valeur": round(r["val"], 2), "seuil_achat": r.get("seuil_achat"), "seuil_vente": r.get("seuil_vente"),
                     "distance": _distance(r)} for r in s["positions"]],
        "en_attente": [{"nom": NOMS.get(o["pair"], o["pair"]), "sens": "achat" if o["side"] == "buy" else "vente",
                        "quantite": str(o["qty"]), "limite": str(o["limit"])} for o in s["pending"]],
        "ordres": [{"ts": f["ts"], "nom": NOMS.get(f["pair"], f["pair"]), "sens": "achat" if f["side"] == "buy" else "vente",
                    "montant": round(float(f["qty"]) * float(f["price"]), 2), "frais": round(float(f["fee"]), 2)}
                   for f in reversed(s["fills"][-10:])],
        "alertes": [{"ts": a["ts"], "message": a.get("message") or a.get("erreur")} for a in alerts],
        "courbe": {"t": [pd.Timestamp(t).isoformat() for t in pts["ts"]],
                   "robot": [round(float(v), 2) for v in pts["equity"]],
                   "achat_simple": [round(float(v), 2) for v in pts["bh_equity"]]},
    }
