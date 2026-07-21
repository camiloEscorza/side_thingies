"""
Estimación de mu, Sigma y las constantes A/B/C/D (spec §6, ecuaciones del .tex).

Ventana de estimación (spec §0): distinta del filtro de inclusión. Se usa el historial común
más largo disponible con tope MAX_ESTIMATION_YEARS (default 10 años). Construimos un panel
BALANCEADO (sin NaN) tomando la ventana trailing más larga posible (hasta el tope) que retenga
una cantidad razonable de activos; los activos demasiado jóvenes para cubrir esa ventana se
excluyen de la estimación (no se acorta la ventana para acomodarlos, para no degradar T).

Shrinkage Ledoit-Wolf: se activa si use_shrinkage="auto" y cond(Sigma) > umbral, o T/N < ratio.
Con flag True se fuerza; con False nunca.
"""

from __future__ import annotations
import numpy as np
import pandas as pd

from .config import (
    MAX_ESTIMATION_YEARS,
    MIN_MONTHS_HISTORY,
    USE_SHRINKAGE,
    SHRINKAGE_COND_THRESHOLD,
    SHRINKAGE_TN_RATIO,
)


def build_estimation_panel(
    monthly_ret: pd.DataFrame,
    survivors: list[str],
    min_assets: int = 15,
) -> pd.DataFrame:
    """
    Panel balanceado (sin NaN) de retornos mensuales para estimar mu/Sigma.

    Se busca la ventana trailing más larga L (en meses), con L <= MAX_ESTIMATION_YEARS*12,
    que deje al menos `min_assets` activos con historia completa. Los activos incompletos en
    esa ventana quedan fuera de la estimación.
    """
    sub = monthly_ret[survivors].copy()
    max_len = MAX_ESTIMATION_YEARS * 12

    best = None
    for L in range(min(max_len, len(sub)), MIN_MONTHS_HISTORY - 1, -1):
        window = sub.iloc[-L:]
        complete_cols = window.columns[window.notna().all()].tolist()
        if len(complete_cols) >= min_assets:
            best = window[complete_cols]
            break

    if best is None:
        # Fallback: usar el tope de ventana y quedarnos con las columnas más completas.
        window = sub.iloc[-max_len:]
        complete_cols = window.columns[window.notna().all()].tolist()
        best = window[complete_cols] if complete_cols else window.dropna(axis=1)

    return best


def estimate(panel: pd.DataFrame) -> dict:
    """
    Estima mu (mensual), Sigma (mensual) y decide shrinkage. Devuelve dict con todo lo necesario.
    """
    from sklearn.covariance import LedoitWolf

    T, N = panel.shape
    mu = panel.mean().values                      # (N,)
    Sigma_sample = panel.cov().values             # (N,N) muestral
    cond_sample = float(np.linalg.cond(Sigma_sample))

    # Decisión de shrinkage
    if USE_SHRINKAGE is True:
        use_shrink = True
        reason = "forzado por config (use_shrinkage=True)"
    elif USE_SHRINKAGE is False:
        use_shrink = False
        reason = "desactivado por config (use_shrinkage=False)"
    else:  # "auto"
        bad_cond = cond_sample > SHRINKAGE_COND_THRESHOLD
        tight_tn = (T / N) < SHRINKAGE_TN_RATIO
        use_shrink = bool(bad_cond or tight_tn)
        if use_shrink:
            reason = (f"auto: cond(Sigma)={cond_sample:.1f} (>{SHRINKAGE_COND_THRESHOLD:.0e}) "
                      if bad_cond else "") + \
                     (f"auto: T/N={T/N:.2f} (<{SHRINKAGE_TN_RATIO})" if tight_tn else "")
            reason = reason.strip()
        else:
            reason = (f"auto: no requerido (cond(Sigma)={cond_sample:.1f}, T/N={T/N:.2f})")

    if use_shrink:
        lw = LedoitWolf().fit(panel.values)
        Sigma = lw.covariance_
        shrink_intensity = float(lw.shrinkage_)
    else:
        Sigma = Sigma_sample
        shrink_intensity = 0.0

    cond_used = float(np.linalg.cond(Sigma))

    # Constantes A, B, C, D (definiciones del .tex, sección 1)
    Sinv = np.linalg.inv(Sigma)
    ones = np.ones(N)
    A = float(ones @ Sinv @ mu)
    B = float(mu @ Sinv @ mu)
    C = float(ones @ Sinv @ ones)
    D = B * C - A * A

    return {
        "tickers": panel.columns.tolist(),
        "T": T,
        "N": N,
        "window_start": panel.index.min(),
        "window_end": panel.index.max(),
        "mu": mu,
        "Sigma": Sigma,
        "Sigma_inv": Sinv,
        "cond_sample": cond_sample,
        "cond_used": cond_used,
        "use_shrinkage": use_shrink,
        "shrinkage_reason": reason,
        "shrinkage_intensity": shrink_intensity,
        "A": A, "B": B, "C": C, "D": D,
    }
