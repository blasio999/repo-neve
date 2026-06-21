"""Yahoo Finance adatletöltés és kalibráció (kezdő ár, volatilitás, drift)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import yfinance as yf


@dataclass
class Calibration:
    """Valós adatból becsült paraméterek a generáláshoz."""

    ticker: str
    s0: float            # kiindulási ár (legutóbbi záróár vagy felülírt)
    mu_daily: float      # átlagos napi log-hozam (nyugodt fázis driftje)
    sigma_daily: float   # napi log-hozam szórás (historikus volatilitás)
    n_obs: int           # a kalibrációhoz használt megfigyelések száma

    @property
    def sigma_annual(self) -> float:
        return self.sigma_daily * np.sqrt(252.0)


def fetch_history(ticker: str, lookback_years: int = 5) -> pd.DataFrame:
    """Napi OHLCV adat letöltése a Yahoo Finance-ről.

    Visszaad egy dátum-indexelt DataFrame-et `Open, High, Low, Close, Volume`
    oszlopokkal. Ez szolgál a kalibrációhoz (Close) és a valós pre-crash
    szakasz adataként is.
    """

    period = f"{max(lookback_years, 1)}y"
    df = yf.download(
        ticker,
        period=period,
        interval="1d",
        auto_adjust=True,
        progress=False,
    )
    if df is None or df.empty:
        raise ValueError(f"Nem sikerült adatot letölteni a(z) '{ticker}' tickerhez.")

    # Több ticker esetén a yfinance MultiIndex oszlopokat ad; itt egyetlen ticker.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(-1)

    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    df.index = pd.to_datetime(df.index).normalize()
    return df


def calibrate(prices: pd.Series, start_price: float | None = None, ticker: str = "") -> Calibration:
    """Kiindulási ár, drift és volatilitás becslése napi záróárakból."""

    prices = prices.dropna()
    if len(prices) < 2:
        raise ValueError("A kalibrációhoz legalább 2 árfolyam-megfigyelés szükséges.")

    log_returns = np.log(prices / prices.shift(1)).dropna()
    mu_daily = float(log_returns.mean())
    sigma_daily = float(log_returns.std(ddof=1))

    s0 = float(start_price) if start_price is not None else float(prices.iloc[-1])

    return Calibration(
        ticker=ticker,
        s0=s0,
        mu_daily=mu_daily,
        sigma_daily=sigma_daily,
        n_obs=int(len(log_returns)),
    )
