"""
Portafolio de mercado value-weighted del propio universo (spec §8).

    w_i = mcap_i / sum_j mcap_j

Market cap desde yfinance (.info['marketCap']); si falla para un ticker, se loggea y se EXCLUYE
del cálculo de pesos VW (pero NO de la frontera). Es el mercado "honesto": está dentro de la
frontera estimada, así la comparación es interna y consistente.

Cross-check externo opcional: serie ^IPSA de Yahoo (solo referencia visual, no es "el" mercado).
"""

from __future__ import annotations
import time
import numpy as np
import pandas as pd

from .config import YF_DELAY
from .optimize import port_stats


def get_market_caps(tickers: list[str]) -> tuple[dict[str, float], list[str]]:
    """Devuelve ({ticker: marketCap}, tickers_sin_mcap)."""
    import yfinance as yf

    caps: dict[str, float] = {}
    missing: list[str] = []
    for t in tickers:
        mc = None
        try:
            info = yf.Ticker(t).info
            mc = info.get("marketCap")
        except Exception:  # noqa: BLE001
            mc = None
        if mc and mc > 0:
            caps[t] = float(mc)
        else:
            missing.append(t)
            print(f"    [warn] sin marketCap para {t}; excluido del VW (no de la frontera)")
        time.sleep(YF_DELAY * 0.3)
    return caps, missing


def market_portfolio(est: dict, rf: float) -> dict:
    """
    Construye el portafolio VW sobre los tickers de estimación. Los pesos de tickers sin mcap
    quedan en 0 (excluidos del VW). Devuelve stats + pesos alineados al orden de est['tickers'].
    """
    tickers = est["tickers"]
    caps, missing = get_market_caps(tickers)

    total = sum(caps.values())
    w = np.array([caps.get(t, 0.0) / total for t in tickers])

    stats = port_stats(w, est["mu"], est["Sigma"], rf)
    stats["missing_mcap"] = missing
    stats["caps"] = caps
    stats["n_in_vw"] = len(caps)
    return stats


def ipsa_reference(monthly_index_returns_end: pd.Timestamp | None = None) -> dict | None:
    """
    Cross-check: (sigma, mu) mensual del índice ^IPSA desde yfinance, si está disponible.
    Devuelve None si no se puede bajar. Solo referencia visual.
    """
    import yfinance as yf

    for symbol in ("^IPSA", "IPSA.SN"):
        try:
            df = yf.download(symbol, period="10y", interval="1mo",
                             auto_adjust=True, progress=False, threads=False)
            if df is None or df.empty:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            px = df["Close"].dropna()
            ret = px.pct_change().dropna()
            if len(ret) < 12:
                continue
            return {"symbol": symbol, "mu": float(ret.mean()), "sigma": float(ret.std())}
        except Exception:  # noqa: BLE001
            continue
    print("    [warn] no se pudo bajar ^IPSA como referencia externa (omitido)")
    return None
