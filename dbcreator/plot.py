"""Grafikonok a generált árfolyam-pályákról.

Önállóan is futtatható egy meglévő CSV-re:

    uv run python -m dbcreator.plot out/spy_crash_40_3d.csv
    uv run python -m dbcreator.plot out/spy_crash_40_3d.csv --save chart.png
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

# A fázisok háttérszínei a sávos kiemeléshez.
PHASE_COLORS = {
    "pre_crash": "#e8f0fe",
    "crash": "#fdecea",
    "recovery": "#fff4e5",
    "post_recovery": "#e9f7ef",
}
PHASE_LABELS = {
    "pre_crash": "nyugodt (pre-crash)",
    "crash": "összeomlás (crash)",
    "recovery": "visszaépülés (recovery)",
    "post_recovery": "nyugodt (post-recovery)",
}


def _phase_spans(dates: pd.Series, phases: pd.Series):
    """Egymást követő azonos fázisok (kezdő, záró dátum, fázisnév) hármasai."""

    spans = []
    start_idx = 0
    for i in range(1, len(phases)):
        if phases.iloc[i] != phases.iloc[start_idx]:
            spans.append((dates.iloc[start_idx], dates.iloc[i], phases.iloc[start_idx]))
            start_idx = i
    spans.append((dates.iloc[start_idx], dates.iloc[-1], phases.iloc[start_idx]))
    return spans


def plot_dataframe(
    df: pd.DataFrame,
    title: str = "Szintetikus árfolyam-pálya",
    save_path: str | Path | None = None,
    show: bool = False,
    phases=None,
):
    """Záróár (fázis-sávokkal) + volume diagram a DataFrame-ből.

    A fázis-sávokhoz a `phases` lista (naponkénti fázis-címke) használható;
    ha nincs megadva és a DataFrame-ben sincs `phase` oszlop, a sávozás kimarad.
    Ha `save_path` meg van adva, PNG-be ment; `show=True` esetén interaktívan
    is megjeleníti.
    """

    import matplotlib

    if save_path is not None and not show:
        matplotlib.use("Agg")  # headless mentés interaktív backend nélkül
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    dates = pd.to_datetime(df["date"])

    if phases is not None:
        phase_series = pd.Series(list(phases), index=df.index)
    elif "phase" in df.columns:
        phase_series = df["phase"]
    else:
        phase_series = None

    fig, (ax_price, ax_vol) = plt.subplots(
        2, 1, figsize=(13, 7), sharex=True, height_ratios=[3, 1], gridspec_kw={"hspace": 0.08}
    )

    # Fázis háttérsávok + jelmagyarázat (ha van fázis-információ).
    if phase_series is not None:
        seen = set()
        for start, end, phase in _phase_spans(dates, phase_series):
            ax_price.axvspan(
                start,
                end,
                color=PHASE_COLORS.get(phase, "#ffffff"),
                label=PHASE_LABELS.get(phase, phase) if phase not in seen else None,
            )
            seen.add(phase)

    # Záróár.
    ax_price.plot(dates, df["close_price"], color="#1f3b6e", linewidth=1.4, label="záróár")

    # Referencia ár (a krízis előtti utolsó nyugodt nap) és mélypont kiemelése.
    if phase_series is not None:
        pre_mask = phase_series == "pre_crash"
        crash_mask = phase_series == "crash"
        if pre_mask.any():
            p_ref = df.loc[pre_mask, "close_price"].iloc[-1]
            ax_price.axhline(p_ref, color="#888888", linestyle="--", linewidth=1, label=f"referencia ár ({p_ref:.2f})")
        if crash_mask.any():
            trough_pos = df.loc[crash_mask, "close_price"].idxmin()
            ax_price.scatter(
                dates.loc[trough_pos], df["close_price"].loc[trough_pos],
                color="#c0392b", zorder=5, s=40, label=f"mélypont ({df['close_price'].loc[trough_pos]:.2f})",
            )

    ax_price.set_ylabel("ár")
    ax_price.set_title(title)
    ax_price.legend(loc="best", fontsize=9, framealpha=0.9)
    ax_price.grid(True, alpha=0.25)

    # Volume.
    ax_vol.bar(dates, df["volume"], width=1.0, color="#7f8c8d", alpha=0.7)
    ax_vol.set_ylabel("volume")
    ax_vol.grid(True, alpha=0.25)
    ax_vol.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax_vol.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax_vol.xaxis.get_major_locator()))

    fig.autofmt_xdate()

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=120, bbox_inches="tight")
        print(f"Grafikon mentve: {save_path}")
    if show:
        plt.show()
    if not show:
        plt.close(fig)

    return fig


def plot_csv(csv_path: str | Path, save_path: str | Path | None = None, show: bool = False):
    """Grafikon egy elmentett CSV-ből."""

    csv_path = Path(csv_path)
    df = pd.read_csv(csv_path)
    return plot_dataframe(df, title=f"Szintetikus pálya — {csv_path.stem}", save_path=save_path, show=show)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generált árfolyam-pálya grafikon megjelenítése.")
    parser.add_argument("csv", help="A megjelenítendő CSV fájl (a generátor kimenete).")
    parser.add_argument("--save", default=None, help="PNG mentési útvonal (alapból megjelenít).")
    parser.add_argument("--no-show", action="store_true", help="Csak mentés, megjelenítés nélkül.")
    args = parser.parse_args()

    show = not args.no_show and args.save is None
    save = args.save
    if not show and save is None:
        save = f"out/{Path(args.csv).stem}.png"
    plot_csv(args.csv, save_path=save, show=show)


if __name__ == "__main__":
    main()
