"""Statut du paper trading protégé, en français : statut.md (lisible sur GitHub)
et statut.html (page autonome avec courbes capital et drawdown)."""
from __future__ import annotations

import html
import json
from decimal import Decimal
from pathlib import Path

import pandas as pd

D = Decimal
NAMES = {"XBTEUR": "BTC/EUR", "ETHEUR": "ETH/EUR", "SOLEUR": "SOL/EUR"}


def _eur(x) -> str:
    return f"{float(x):,.2f} €".replace(",", " ").replace(".", ",")


def _pc(x: float, sign: bool = True) -> str:
    return (f"{100 * x:+.2f} %" if sign else f"{100 * x:.2f} %").replace(".", ",")


def _dd(s: pd.Series) -> pd.Series:
    return s / s.cummax() - 1


def _seuil(dec: dict, p: str, on: bool) -> str:
    key = "seuil_vente" if on else "seuil_achat"
    if p not in dec.get(key, {}) or p not in dec.get("closes", {}):
        return "n.d."
    v, c = dec[key][p], dec["closes"][p]
    return f"{'vente' if on else 'achat'} si clôture {'<' if on else '>'} {_eur(v)} ({_pc(v / c - 1)} vs clôture)"


def summarize_state(state_dir: Path) -> dict | None:
    state_dir = Path(state_dir)
    sp, ep = state_dir / "protege_etat.json", state_dir / "protege_equity.csv"
    if not sp.exists() or not ep.exists():
        return None
    st = json.loads(sp.read_text())
    eq = pd.read_csv(ep, parse_dates=["ts"])
    if eq.empty:
        return None
    last = eq.iloc[-1]
    init = float(st["broker"]["initial_cash"])
    pairs = st["config"]["pairs"]
    prices = {p: D(str(last[f"px_{p}"])) for p in pairs}
    total = D(str(last["equity"]))
    targets = (st.get("decision") or {}).get("targets", {})
    signals = st.get("signals", {})
    dec = st.get("decision") or {}
    pos_rows = []
    for p in pairs:
        q = D(st["broker"]["positions"].get(p, "0"))
        v = q * prices[p]
        pos_rows.append({"paire": NAMES.get(p, p), "quantite": f"{q.normalize()}", "prix": _eur(prices[p]), "valeur": _eur(v),
                         "poids": _pc(float(v / total) if total else 0, False), "cible": _pc(float(targets.get(p, 0)), False),
                         "tendance": "haussière (investi)" if signals.get(p, 0) >= 1 else "baissière (cash)",
                         "seuil": _seuil(dec, p, signals.get(p, 0) >= 1),
                         "code": p, "investi": signals.get(p, 0) >= 1, "px": float(prices[p]), "val": float(v),
                         "seuil_achat": (dec.get("seuil_achat") or {}).get(p), "seuil_vente": (dec.get("seuil_vente") or {}).get(p)})
    fills = st["broker"]["fills"]
    started = pd.Timestamp(st["started_at"])
    days = (eq["ts"].iloc[-1] - started).total_seconds() / 86400
    return {
        "maj": eq["ts"].iloc[-1], "debut": started, "jours": days, "init": init,
        "equity": float(last["equity"]), "bh": float(last["bh_equity"]), "cash": float(last["cash"]),
        "perf": float(last["equity"]) / init - 1, "perf_bh": float(last["bh_equity"]) / init - 1,
        "dd": float(_dd(eq["equity"]).iloc[-1]), "mdd": float(_dd(eq["equity"]).min()),
        "dd_bh": float(_dd(eq["bh_equity"]).iloc[-1]), "mdd_bh": float(_dd(eq["bh_equity"]).min()),
        "frais": float(D(st["broker"]["fees_paid"])), "n_ordres": len(fills),
        "n_maker": sum(1 for f in fills if f["liquidity"] == "maker"), "positions": pos_rows,
        "pending": st.get("pending", []), "fills": fills[-10:], "decision": st.get("decision"), "series": eq,
    }


def _journal_alerts(state_dir: Path, n: int = 5) -> list[dict]:
    jp = Path(state_dir) / "protege_journal.jsonl"
    if not jp.exists():
        return []
    out = []
    for line in jp.read_text().splitlines()[-500:]:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("evt") in ("erreur", "alerte"):
            out.append(r)
    return out[-n:]


def render_details_markdown(s: dict, alerts: list[dict]) -> str:
    L = ["# Exposition crypto protégée : statut du paper trading", "",
         "> **SIMULATION** : aucun ordre réel, aucune clé API. Données publiques Kraken réelles.", "",
         f"Mise à jour : {s['maj']:%Y-%m-%d %H:%M} UTC. Démarré le {s['debut']:%Y-%m-%d %H:%M} UTC ({s['jours']:.1f} jours).", "",
         "| | Portefeuille protégé | Buy-and-hold équipondéré |", "|---|---|---|",
         f"| Valeur | {_eur(s['equity'])} | {_eur(s['bh'])} |",
         f"| Performance depuis le début | {_pc(s['perf'])} | {_pc(s['perf_bh'])} |",
         f"| Drawdown actuel | {_pc(s['dd'])} | {_pc(s['dd_bh'])} |",
         f"| Drawdown maximal | {_pc(s['mdd'])} | {_pc(s['mdd_bh'])} |", "",
         f"Cash : {_eur(s['cash'])}. Frais payés : {_eur(s['frais'])}. Ordres exécutés : {s['n_ordres']} "
         f"(dont {s['n_maker']} en maker).", "", "## Positions", "",
         "| Paire | Quantité | Prix | Valeur | Poids | Cible | Tendance (SMA 50, bande 2 %) | Prochain signal |", "|---|---|---|---|---|---|---|---|"]
    for r in s["positions"]:
        L.append(f"| {r['paire']} | {r['quantite']} | {r['prix']} | {r['valeur']} | {r['poids']} | {r['cible']} | {r['tendance']} | {r['seuil']} |")
    if s["decision"]:
        L += ["", f"Dernière décision : {s['decision']['id']} (bougie du {s['decision']['bar'][:10]}), phase {s['decision']['phase']}."]
    if s["pending"]:
        L += ["", "## Ordres limites simulés en attente", "", "| Paire | Sens | Quantité | Prix limite |", "|---|---|---|---|"]
        for o in s["pending"]:
            L.append(f"| {NAMES.get(o['pair'], o['pair'])} | {'achat' if o['side'] == 'buy' else 'vente'} | {o['qty']} | {o['limit']} |")
    if s["fills"]:
        L += ["", "## Dernières exécutions simulées", "", "| Date | Paire | Sens | Quantité | Prix | Frais | Type |", "|---|---|---|---|---|---|---|"]
        for f in reversed(s["fills"]):
            L.append(f"| {f['ts'][:16]} | {NAMES.get(f['pair'], f['pair'])} | {'achat' if f['side'] == 'buy' else 'vente'} | {f['qty']} | "
                     f"{_eur(f['price'])} | {_eur(f['fee'])} | {f['liquidity']} |")
    if alerts:
        L += ["", "## Alertes récentes", ""] + [f"- {a['ts'][:16]} : {a.get('message') or a.get('erreur')}" for a in alerts]
    L += ["", "Rappel : quelques semaines de paper trading valident l'exécution, pas la stratégie. "
              "La protection ne se juge que pendant une vraie chute du marché."]
    return "\n".join(L) + "\n"


def _svg_lines(series: list[tuple[str, str, list[float]]], times: list[str], h: int = 220, pct_axis: bool = False) -> str:
    w, pl, pr, pt, pb = 760, 64, 16, 12, 28
    vals = [v for _, _, s in series for v in s]
    lo, hi = min(vals), max(vals)
    if pct_axis:  # drawdown : axe de min(creux, -5 %) à 0
        lo, hi = min(lo * 1.1, -0.05), 0.0
    elif hi - lo < 1e-9:
        lo, hi = lo - 1, hi + 1
    if not pct_axis:
        pad = (hi - lo) * 0.08
        lo, hi = lo - pad, hi + pad
    n = len(times)
    x = (lambda i: pl + (w - pl - pr) * (i / max(n - 1, 1)))
    y = (lambda v: pt + (h - pt - pb) * (1 - (v - lo) / (hi - lo)))
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" class="chart" data-n="{n}">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        lab = f"{100 * v:.0f} %" if pct_axis else f"{v:,.0f} €".replace(",", " ")
        parts.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{pl - 6}" y="{y(v) + 4:.1f}" class="ax" text-anchor="end">{lab}</text>')
    for i in (0, n - 1):
        parts.append(f'<text x="{x(i):.1f}" y="{h - 8}" class="ax" text-anchor="{"start" if i == 0 else "end"}">{times[i][:10]}</text>')
    for cls, name, s in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(s))
        parts.append(f'<polyline points="{pts}" class="{cls}" fill="none"><title>{html.escape(name)}</title></polyline>')
    parts.append('<line class="cross" x1="0" x2="0" y1="0" y2="0" visibility="hidden"/></svg>')
    return "".join(parts)


def render_html(s: dict, md: str) -> str:
    eq = s["series"]
    times = [t.isoformat() for t in eq["ts"]]
    e, b = eq["equity"].astype(float).tolist(), eq["bh_equity"].astype(float).tolist()
    de, db = _dd(eq["equity"]).tolist(), _dd(eq["bh_equity"]).tolist()
    data = json.dumps({"t": [t[:16].replace("T", " ") for t in times], "e": e, "b": b, "de": de, "db": db})
    c1 = _svg_lines([("s1", "Protégé", e), ("s2", "Buy-and-hold", b)], times)
    c2 = _svg_lines([("s1", "Protégé", de), ("s2", "Buy-and-hold", db)], times, h=160, pct_axis=True)
    rows = "".join(f"<tr><td>{r['paire']}</td><td>{r['quantite']}</td><td>{r['prix']}</td><td>{r['valeur']}</td><td>{r['poids']}</td>"
                   f"<td>{r['cible']}</td><td>{r['tendance']}</td><td>{r['seuil']}</td></tr>" for r in s["positions"])
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Exposition protégée : statut</title><style>
.viz-root{{color-scheme:light;--surface-1:#fff;--text-primary:#191919;--text-secondary:#666;--grid:#e6e6e6;--series-1:#257de0;--series-2:#f47230}}
@media (prefers-color-scheme:dark){{.viz-root{{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333;--series-1:#338ced;--series-2:#e76624}}}}
body{{margin:0}} .viz-root{{background:var(--surface-1);color:var(--text-primary);font:15px/1.45 system-ui,sans-serif;padding:20px;max-width:820px;margin:auto;min-height:100vh}}
.banner{{border:1px solid var(--text-secondary);border-radius:6px;padding:6px 10px;display:inline-block;font-weight:600}}
.kpis{{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}} .kpi{{flex:1 1 170px;border:1px solid var(--grid);border-radius:8px;padding:10px}}
.kpi b{{font-size:22px;display:block}} .muted{{color:var(--text-secondary);font-size:13px}}
.chart{{width:100%;height:auto}} .grid{{stroke:var(--grid);stroke-width:1}} .ax{{fill:var(--text-secondary);font-size:11px}}
.s1{{stroke:var(--series-1);stroke-width:2}} .s2{{stroke:var(--series-2);stroke-width:2}} .cross{{stroke:var(--text-secondary);stroke-width:1}}
.legend span{{margin-right:14px}} .sw{{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:5px}}
#tip{{position:fixed;pointer-events:none;background:var(--surface-1);border:1px solid var(--grid);border-radius:6px;padding:6px 8px;font-size:12px;display:none}}
table{{border-collapse:collapse;width:100%;font-size:13px}} td,th{{border-bottom:1px solid var(--grid);padding:5px;text-align:left}}
details{{margin-top:18px}} pre{{white-space:pre-wrap;font-size:12px}}
</style></head><body><div class="viz-root">
<div class="banner">SIMULATION : aucun ordre réel</div>
<h1>Exposition crypto protégée</h1>
<p class="muted">Mise à jour {s['maj']:%Y-%m-%d %H:%M} UTC · démarré il y a {s['jours']:.1f} jours · capital initial {_eur(s['init'])}</p>
<div class="kpis">
<div class="kpi"><span class="muted">Portefeuille protégé</span><b>{_eur(s['equity'])}</b>{_pc(s['perf'])} · drawdown max {_pc(s['mdd'])}</div>
<div class="kpi"><span class="muted">Buy-and-hold équipondéré</span><b>{_eur(s['bh'])}</b>{_pc(s['perf_bh'])} · drawdown max {_pc(s['mdd_bh'])}</div>
<div class="kpi"><span class="muted">Frais payés · ordres</span><b>{_eur(s['frais'])}</b>{s['n_ordres']} ordres dont {s['n_maker']} maker</div>
</div>
<div class="legend"><span><i class="sw" style="background:var(--series-1)"></i>Protégé</span><span><i class="sw" style="background:var(--series-2)"></i>Buy-and-hold</span></div>
<h3>Valeur du portefeuille</h3>{c1}<h3>Drawdown</h3>{c2}
<h3>Positions</h3><table><tr><th>Paire</th><th>Quantité</th><th>Prix</th><th>Valeur</th><th>Poids</th><th>Cible</th><th>Tendance</th><th>Prochain signal</th></tr>{rows}</table>
<details><summary>Détail complet (tableau)</summary><pre>{html.escape(md)}</pre></details>
<div id="tip"></div></div>
<script>
const D={data};const tip=document.getElementById('tip');
const eur=v=>v.toLocaleString('fr-FR',{{minimumFractionDigits:2,maximumFractionDigits:2}})+' €';
const pc=v=>(100*v).toLocaleString('fr-FR',{{maximumFractionDigits:2}})+' %';
document.querySelectorAll('svg.chart').forEach((svg,k)=>{{
  const cross=svg.querySelector('.cross');const vb=svg.viewBox.baseVal;
  svg.addEventListener('mousemove',ev=>{{const r=svg.getBoundingClientRect();const px=(ev.clientX-r.left)/r.width*vb.width;
    const n=D.t.length;const i=Math.max(0,Math.min(n-1,Math.round((px-64)/(vb.width-80)*(n-1))));const x=64+(vb.width-80)*(i/Math.max(n-1,1));
    cross.setAttribute('x1',x);cross.setAttribute('x2',x);cross.setAttribute('y1',12);cross.setAttribute('y2',vb.height-28);cross.setAttribute('visibility','visible');
    tip.style.display='block';tip.style.left=(ev.clientX+12)+'px';tip.style.top=(ev.clientY+12)+'px';
    tip.innerHTML=D.t[i]+' UTC<br>Protégé : '+(k?pc(D.de[i]):eur(D.e[i]))+'<br>Buy-and-hold : '+(k?pc(D.db[i]):eur(D.b[i]));}});
  svg.addEventListener('mouseleave',()=>{{tip.style.display='none';cross.setAttribute('visibility','hidden');}});
}});
</script></body></html>"""


def write_status(state_dir: Path) -> str | None:
    s = summarize_state(state_dir)
    if s is None:
        return None
    alerts = _journal_alerts(state_dir)
    details = render_details_markdown(s, alerts)
    from .dashboard import write_dashboard
    md = write_dashboard(s, alerts, details, Path(state_dir))
    Path(state_dir, "statut.md").write_text(md)
    Path(state_dir, "statut.html").write_text(render_html(s, details))
    return md
