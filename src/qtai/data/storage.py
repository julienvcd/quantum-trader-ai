"""Stockage Parquet partitionné + requêtes DuckDB.

Arborescence : <data_dir>/<dataset>/pair=<PAIR>/interval=<n>/<fichier>.parquet
Les écritures sont idempotentes : dédoublonnage par clé à la consolidation.
"""
from __future__ import annotations

import uuid
from pathlib import Path

import duckdb
import pandas as pd

KEYS = {"ohlc": ["open_time"], "day_prices": ["open_time"], "trades": ["trade_id"], "ticker": ["symbol", "event_time", "received_time"],
        "ws_raw": ["channel", "symbol", "received_time", "payload"], "book_samples": ["symbol", "received_time"]}


def _partition(root: Path, dataset: str, pair: str, interval: int | None) -> Path:
    p = root / dataset / f"pair={pair.replace('/', '')}"
    if interval is not None:
        p = p / f"interval={interval}"
    return p


def append(root: Path, dataset: str, pair: str, df: pd.DataFrame, interval: int | None = None) -> Path | None:
    if df.empty:
        return None
    part = _partition(root, dataset, pair, interval)
    part.mkdir(parents=True, exist_ok=True)
    path = part / f"{pd.Timestamp.now(tz='UTC').strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}.parquet"
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.rename(path)  # écriture atomique
    return path


def load(root: Path, dataset: str, pair: str, interval: int | None = None) -> pd.DataFrame:
    """Charge et déduplique (garde la première réception pour chaque clé)."""
    part = _partition(root, dataset, pair, interval)
    files = sorted(part.glob("*.parquet"))
    if not files:
        return pd.DataFrame()
    keys = KEYS[dataset]
    order = keys[0]
    con = duckdb.connect()
    try:
        glob = str(part / "*.parquet")
        q = f"""
            SELECT * EXCLUDE (rn) FROM (
              SELECT *, row_number() OVER (PARTITION BY {', '.join(keys)} ORDER BY received_time) AS rn
              FROM read_parquet('{glob}')
            ) WHERE rn = 1 ORDER BY {order}
        """
        df = con.execute(q).df()
    finally:
        con.close()
    for c in df.columns:
        if c.endswith("_time") and not isinstance(df[c].dtype, pd.DatetimeTZDtype):
            df[c] = pd.to_datetime(df[c], utc=True)
    return df


def compact(root: Path, dataset: str, pair: str, interval: int | None = None) -> None:
    df = load(root, dataset, pair, interval)
    if df.empty:
        return
    part = _partition(root, dataset, pair, interval)
    old = list(part.glob("*.parquet"))
    new = append(root, dataset, pair, df, interval)
    for f in old:
        if f != new:
            f.unlink()
