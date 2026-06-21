"""CLI: szintetikus tőzsdei krízis-adatbázis generálása szcenárió alapján."""

from __future__ import annotations

import argparse
from pathlib import Path

from dbcreator import (
    calibrate,
    fetch_history,
    generate,
    load_scenario,
    realized_metrics,
    save_csv,
    to_dataframe,
)


def run(scenario_path: str, out_path: str, plot_path: str | None = None, show: bool = False) -> None:
    scenario = load_scenario(scenario_path)
    print(f"Szcenárió betöltve: {scenario_path}  (ticker: {scenario.ticker})")

    print(f"Adatletöltés a Yahoo Finance-ről ({scenario.ticker}) ...")
    real = fetch_history(scenario.ticker, scenario.calibration.lookback_years)
    calib = calibrate(real["Close"], start_price=scenario.start_price, ticker=scenario.ticker)
    print(
        f"Kalibráció: s0={calib.s0:.2f}  "
        f"napi vol={calib.sigma_daily:.4f}  "
        f"éves vol={calib.sigma_annual:.2%}  "
        f"(n={calib.n_obs})"
    )

    path = generate(scenario, calib)
    df = to_dataframe(path, real)

    saved = save_csv(df, out_path)
    print(f"Mentve: {saved}  ({len(df)} sor)")

    m = realized_metrics(path)
    print("\n--- Realizált vs. cél ---")
    print(f"  referencia ár (P_ref):   {m['p_ref']}")
    print(f"  mélypont (trough):       {m['trough']}")
    print(
        f"  esés:                    {m['realized_drop_pct']}%  "
        f"(cél: {m['target_drop_pct']}%, {int(m['target_crash_days'])} nap alatt)"
    )
    rec = m["realized_recovery_days"]
    rec_str = "nem épült vissza a horizonton belül" if rec != rec else f"{int(rec)} nap"
    print(f"  visszaépülés:            {rec_str}  (cél: {int(m['target_recovery_days'])} nap)")

    if plot_path is not None or show:
        from dbcreator.plot import plot_dataframe

        plot_dataframe(
            df,
            title=f"Valós pre-crash + szintetikus krízis — {Path(scenario_path).stem}",
            save_path=plot_path,
            show=show,
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Szintetikus tőzsdei krízis-adatbázis generátor."
    )
    parser.add_argument(
        "--scenario",
        default="scenarios/spy_crash_40_3d.yaml",
        help="Szcenárió fájl (YAML vagy JSON).",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Kimeneti CSV útvonal (alapból out/<szcenárió-név>.csv).",
    )
    parser.add_argument(
        "--plot",
        nargs="?",
        const="__default__",
        default=None,
        help="Grafikon PNG mentése (út megadható; alapból out/<szcenárió-név>.png).",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Grafikon interaktív megjelenítése (ablakban).",
    )
    args = parser.parse_args()

    out = args.out or f"out/{Path(args.scenario).stem}.csv"
    plot_path = None
    if args.plot is not None:
        plot_path = (
            f"out/{Path(args.scenario).stem}.png" if args.plot == "__default__" else args.plot
        )
    run(args.scenario, out, plot_path=plot_path, show=args.show)


if __name__ == "__main__":
    main()
