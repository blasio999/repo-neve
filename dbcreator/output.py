"""DataFrame összeállítás, CSV mentés és realizált metrikák.

A kimenet egyetlen folytonos idősor: a krízis előtti (pre-crash) szakasz a Yahoo
Finance VALÓS adata (valós napok + OHLCV), majd erre folytatólagosan a generált
crash / recovery / post-recovery szakasz épül.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from dbcreator.data import fetch_history  # noqa: F401  (kényelmi reexport)
from dbcreator.generator import GeneratedPath

# A kimeneti CSV oszlopai (sorrendben). A 'phase' szándékosan kimarad.
CSV_COLUMNS = [
    "date",
    "close_price",
    "max_price",
    "min_price",
    "open_price",
    "volume",
    "id",
    "uic",
]


def _synthetic_ohlc(closes: np.ndarray, anchor: float, sigma: float, base_vol: float, phases, rng):
    """OHLC + volume szintetizálása a generált záróárakból.

    `anchor` az előző (valós) nap záróára, ezzel folytonos az első open.
    `base_vol` a valós átlagos volume, hogy a forgalom is folytonos legyen.
    """

    n = len(closes)

    open_ = np.empty(n)
    open_[0] = anchor
    open_[1:] = closes[:-1]

    span = np.abs(rng.normal(0.0, sigma, size=n)) * closes
    base_hi = np.maximum(open_, closes)
    base_lo = np.minimum(open_, closes)
    high = base_hi + np.abs(rng.normal(0.0, 0.5, size=n)) * span
    low = base_lo - np.abs(rng.normal(0.0, 0.5, size=n)) * span
    low = np.minimum(low, base_lo)
    high = np.maximum(high, base_hi)

    # A forgalom a valós átlagból indul, krízis/visszaépülés alatt megemelve.
    phase_mult = np.array(
        [3.0 if p == "crash" else 1.8 if p == "recovery" else 1.0 for p in phases]
    )
    volume = (base_vol * phase_mult * rng.uniform(0.8, 1.2, size=n)).astype(int)

    return open_, high, low, volume


def to_dataframe(path: GeneratedPath, real: pd.DataFrame) -> pd.DataFrame:
    """Valós pre-crash + generált szakasz egyetlen folytonos OHLCV DataFrame-ben.

    `real`: a `fetch_history` által visszaadott valós OHLCV (dátum-indexelt).
    A visszaadott DataFrame tartalmaz egy 'phase' oszlopot is (a rajzoláshoz);
    a `save_csv` ezt nem írja ki.
    """

    ph = path.scenario.phases
    ticker = path.scenario.ticker
    sigma = path.calibration.sigma_daily

    # --- Valós pre-crash szakasz: az utolsó (pre_crash_days + 1) valós nap. ---
    pre_n = ph.pre_crash_days + 1
    real_tail = real.iloc[-pre_n:]
    real_dates = real_tail.index

    # --- Generált szakasz dátumai: a valós utolsó nap UTÁNI munkanapok. ---
    synth_closes = path.closes
    m = len(synth_closes)
    last_real_date = real_dates[-1]
    synth_dates = pd.bdate_range(start=last_real_date, periods=m + 1)[1:]

    rng = np.random.default_rng(path.scenario.seed + 1)
    base_vol = float(real_tail["Volume"].mean())
    s_open, s_high, s_low, s_vol = _synthetic_ohlc(
        synth_closes,
        anchor=float(real_tail["Close"].iloc[-1]),
        sigma=sigma,
        base_vol=base_vol,
        phases=path.phases,
        rng=rng,
    )

    # --- Összefűzés egyetlen folytonos idősorrá. ---
    dates = real_dates.append(synth_dates)
    close = np.concatenate([real_tail["Close"].to_numpy(), synth_closes])
    high = np.concatenate([real_tail["High"].to_numpy(), s_high])
    low = np.concatenate([real_tail["Low"].to_numpy(), s_low])
    open_ = np.concatenate([real_tail["Open"].to_numpy(), s_open])
    volume = np.concatenate([real_tail["Volume"].to_numpy().astype(int), s_vol])
    phases = ["pre_crash"] * len(real_tail) + list(path.phases)
    n = len(dates)

    df = pd.DataFrame(
        {
            "date": dates,
            "close_price": np.round(close, 4),
            "max_price": np.round(high, 4),
            "min_price": np.round(low, 4),
            "open_price": np.round(open_, 4),
            "volume": volume,
            "id": np.arange(n),
            "uic": ticker,
            "phase": phases,
        }
    )
    return df


def save_csv(df: pd.DataFrame, path: str | Path) -> Path:
    """DataFrame mentése CSV-be a rögzített oszlopokkal (a 'phase' kimarad)."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df[CSV_COLUMNS].to_csv(path, index=False)
    return path


def realized_metrics(path: GeneratedPath) -> dict[str, float]:
    """Realizált esés, esés-időtartam és visszaépülési idő a célok ellenőrzéséhez."""

    closes = path.closes  # a generált szakasz (a crash a 0. indextől indul)
    ph = path.scenario.phases
    crash_end = ph.crash.horizon_days  # kizárólagos felső index a crash ablakra

    p_ref = path.p_ref
    trough = float(closes[:crash_end].min())
    realized_drop_pct = (p_ref - trough) / p_ref * 100.0

    # Visszaépülés: a mélypont napjától hány nap, míg eléri/meghaladja a referenciát.
    trough_idx = int(np.argmin(closes[:crash_end]))
    recovery_days = float("nan")
    for i in range(trough_idx + 1, len(closes)):
        if closes[i] >= p_ref:
            recovery_days = float(i - trough_idx)
            break

    return {
        "p_ref": round(p_ref, 4),
        "trough": round(trough, 4),
        "target_drop_pct": float(ph.crash.drop_pct),
        "realized_drop_pct": round(realized_drop_pct, 2),
        "target_crash_days": float(ph.crash.horizon_days),
        "target_recovery_days": float(ph.recovery.days),
        "realized_recovery_days": recovery_days,
    }
