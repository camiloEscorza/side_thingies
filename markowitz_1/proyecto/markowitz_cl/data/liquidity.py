"""
Filtro de inclusión (36 meses de historia) + filtro de liquidez (spec §4).

Orden (importante, spec §3/§0):
  1) Filtro de inclusión: >= MIN_MONTHS_HISTORY meses con retorno válido. Se aplica ANTES de
     recortar a la ventana común, para no botar activos con historia parcial al inicio.
  2) Filtro de liquidez sobre datos DIARIOS, ventana trailing (default 24 meses):
       a) Dollar volume medio diario = mean(Close * Volume). Botar el decil inferior.
       b) Fracción de días con retorno cero (staleness). Botar los que superen el umbral.

Devuelve la lista de tickers sobrevivientes y un log detallado por etapa para el reporte.
"""

from __future__ import annotations
import numpy as np
import pandas as pd

from ..config import (
    MIN_MONTHS_HISTORY,
    LIQUIDITY_TRAILING_MONTHS,
    DOLLAR_VOLUME_DROP_QUANTILE,
    MAX_ZERO_RETURN_FRACTION,
)


def inclusion_filter(monthly_ret: pd.DataFrame) -> list[str]:
    """Tickers con >= MIN_MONTHS_HISTORY retornos mensuales válidos (no NaN)."""
    counts = monthly_ret.notna().sum()
    return counts[counts >= MIN_MONTHS_HISTORY].index.tolist()


def liquidity_filter(
    daily_close: pd.DataFrame,
    daily_volume: pd.DataFrame,
    candidates: list[str],
) -> tuple[list[str], pd.DataFrame]:
    """
    Aplica los dos criterios de liquidez sobre la ventana trailing.
    Devuelve (sobrevivientes, tabla de métricas por ticker).
    """
    cutoff = daily_close.index.max() - pd.DateOffset(months=LIQUIDITY_TRAILING_MONTHS)
    close = daily_close.loc[daily_close.index >= cutoff, candidates]
    vol = daily_volume.loc[daily_volume.index >= cutoff, candidates]

    dollar_vol = (close * vol).mean(skipna=True)          # monto medio diario transado

    daily_ret = close.pct_change(fill_method=None)
    # Fracción de días con retorno exactamente cero, sobre días con dato válido.
    zero_frac = {}
    for t in candidates:
        r = daily_ret[t].dropna()
        zero_frac[t] = float((r == 0).mean()) if len(r) else 1.0
    zero_frac = pd.Series(zero_frac)

    metrics = pd.DataFrame({"dollar_volume": dollar_vol, "zero_return_frac": zero_frac})

    # (a) botar el decil inferior de dollar volume
    dv_threshold = metrics["dollar_volume"].quantile(DOLLAR_VOLUME_DROP_QUANTILE)
    metrics["pass_dollar_volume"] = metrics["dollar_volume"] > dv_threshold
    # (b) botar staleness alto
    metrics["pass_staleness"] = metrics["zero_return_frac"] <= MAX_ZERO_RETURN_FRACTION

    metrics["pass"] = metrics["pass_dollar_volume"] & metrics["pass_staleness"]
    survivors = metrics.index[metrics["pass"]].tolist()
    return survivors, metrics


def apply_filters(
    monthly_ret: pd.DataFrame,
    daily_close: pd.DataFrame,
    daily_volume: pd.DataFrame,
) -> tuple[list[str], dict]:
    """
    Orquesta inclusión + liquidez. Devuelve (sobrevivientes, log).
    """
    log: dict = {}
    n0 = monthly_ret.shape[1]

    included = inclusion_filter(monthly_ret)
    dropped_inclusion = sorted(set(monthly_ret.columns) - set(included))

    survivors, metrics = liquidity_filter(daily_close, daily_volume, included)
    dropped_liquidity = sorted(set(included) - set(survivors))

    log["n_candidates"] = n0
    log["n_after_inclusion"] = len(included)
    log["n_after_liquidity"] = len(survivors)
    log["dropped_inclusion"] = dropped_inclusion
    log["dropped_liquidity"] = dropped_liquidity
    log["metrics"] = metrics

    print(f"  Filtro inclusión (>= {MIN_MONTHS_HISTORY}m): {n0} -> {len(included)} "
          f"(botados {len(dropped_inclusion)})")
    print(f"  Filtro liquidez (dv decil inf + staleness>{MAX_ZERO_RETURN_FRACTION:.0%}): "
          f"{len(included)} -> {len(survivors)} (botados {len(dropped_liquidity)})")
    return survivors, log
