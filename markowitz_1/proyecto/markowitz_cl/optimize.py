"""
Optimización de portafolios (spec §7). Implementa LITERALMENTE las fórmulas cerradas del
`markowitz_derivacion.tex` (ecuaciones 1-4) para el caso sin restricción, y resuelve el caso
con no-short vía QP (cvxpy).

Todo en unidades MENSUALES. La anualización se hace solo al reportar/graficar.
"""

from __future__ import annotations
import numpy as np

from .config import FRONTIER_POINTS, FRONTIER_MU_PAD


# ----------------------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------------------
def port_stats(w: np.ndarray, mu: np.ndarray, Sigma: np.ndarray, rf: float) -> dict:
    """Retorno, sigma y Sharpe (mensuales) de un portafolio de pesos w."""
    mp = float(w @ mu)
    var = float(w @ Sigma @ w)
    sd = float(np.sqrt(max(var, 0.0)))
    sharpe = (mp - rf) / sd if sd > 0 else np.nan
    return {"mu": mp, "sigma": sd, "var": var, "sharpe": sharpe, "w": w}


# ----------------------------------------------------------------------------------------
# Caso sin restricción (fórmulas cerradas del .tex)
# ----------------------------------------------------------------------------------------
def gmv_portfolio(est: dict) -> dict:
    """Portafolio de mínima varianza global: w = Sigma^{-1} 1 / (1' Sigma^{-1} 1)."""
    Sinv, N = est["Sigma_inv"], est["N"]
    ones = np.ones(N)
    w = Sinv @ ones / est["C"]
    return {"w": w, "mu": est["A"] / est["C"], "var": 1.0 / est["C"],
            "sigma": np.sqrt(1.0 / est["C"])}


def tangency_portfolio(est: dict, rf: float) -> dict:
    """
    Portafolio tangente (ec. 4 del .tex):
        w = Sigma^{-1}(mu - rf 1) / (A - C rf)
    con mu_tan = (B - A rf)/(A - C rf), var y pendiente CML S* = sqrt(B - 2A rf + C rf^2).
    """
    Sinv, mu, N = est["Sigma_inv"], est["mu"], est["N"]
    A, B, C = est["A"], est["B"], est["C"]
    ones = np.ones(N)
    excess = mu - rf * ones
    denom = A - C * rf
    w = (Sinv @ excess) / denom
    mu_tan = (B - A * rf) / denom
    var_tan = (B - 2 * A * rf + C * rf * rf) / (denom * denom)
    slope = np.sqrt(max(B - 2 * A * rf + C * rf * rf, 0.0))  # S*
    return {"w": w, "mu": mu_tan, "var": var_tan, "sigma": np.sqrt(max(var_tan, 0.0)),
            "sharpe": slope, "cml_slope": slope}


def frontier_unconstrained(est: dict, mu_grid: np.ndarray) -> dict:
    """Hipérbola de mínima varianza: sigma^2 = (C mu^2 - 2A mu + B)/D (ec. 3)."""
    A, B, C, D = est["A"], est["B"], est["C"], est["D"]
    var = (C * mu_grid ** 2 - 2 * A * mu_grid + B) / D
    var = np.clip(var, 0.0, None)
    return {"mu": mu_grid, "sigma": np.sqrt(var)}


def make_mu_grid(est: dict, extra_mu: list[float] | None = None) -> np.ndarray:
    """
    Grilla de retornos objetivo. Cubre el rango de mu individuales y, además, cualquier retorno
    clave adicional (p.ej. el del portafolio tangente o el GMV), para que la hipérbola dibujada
    contenga esos puntos y la CML se vea efectivamente tangente. In-sample la tangente puede
    quedar bastante por encima del rango de activos individuales; esto la incluye.
    """
    mu = est["mu"]
    vals = [mu.min(), mu.max()]
    if extra_mu:
        vals += [float(x) for x in extra_mu if np.isfinite(x)]
    lo, hi = min(vals), max(vals)
    span = hi - lo
    return np.linspace(lo - FRONTIER_MU_PAD * span, hi + FRONTIER_MU_PAD * span, FRONTIER_POINTS)


# ----------------------------------------------------------------------------------------
# Caso con no-short (QP, cvxpy)
# ----------------------------------------------------------------------------------------
def frontier_noshort(est: dict, mu_grid: np.ndarray) -> dict:
    """
    Frontera con no-short barriendo mu_p:
        min 1/2 w'Sigma w  s.a.  w'mu = mu_p, w'1 = 1, w >= 0.
    Los puntos infactibles / no convergidos se saltan (no se crashea el barrido).
    """
    import cvxpy as cp

    Sigma, mu, N = est["Sigma"], est["mu"], est["N"]
    Spsd = cp.psd_wrap(Sigma)

    mus, sigmas = [], []
    for target in mu_grid:
        w = cp.Variable(N)
        obj = cp.Minimize(0.5 * cp.quad_form(w, Spsd))
        cons = [cp.sum(w) == 1, mu @ w == target, w >= 0]
        prob = cp.Problem(obj, cons)
        try:
            prob.solve(solver=cp.OSQP, verbose=False)
        except Exception:  # noqa: BLE001
            try:
                prob.solve(solver=cp.ECOS, verbose=False)
            except Exception:  # noqa: BLE001
                continue
        if prob.status not in ("optimal", "optimal_inaccurate") or w.value is None:
            continue
        wv = np.asarray(w.value).ravel()
        mus.append(float(wv @ mu))
        sigmas.append(float(np.sqrt(max(wv @ Sigma @ wv, 0.0))))

    order = np.argsort(mus)
    return {"mu": np.array(mus)[order], "sigma": np.array(sigmas)[order]}


def tangency_noshort(est: dict, rf: float) -> dict:
    """
    Tangente con no-short = máximo Sharpe sujeto a w>=0, w'1=1.
    Reformulación convexa estándar:
        min w'Sigma w  s.a.  (mu - rf 1)'w = 1, w >= 0,
    y luego normalizar w <- w / (1'w). Equivale a maximizar la razón de Sharpe.
    """
    import cvxpy as cp

    Sigma, mu, N = est["Sigma"], est["mu"], est["N"]
    Spsd = cp.psd_wrap(Sigma)
    excess = mu - rf * np.ones(N)

    w = cp.Variable(N)
    obj = cp.Minimize(cp.quad_form(w, Spsd))
    cons = [excess @ w == 1, w >= 0]
    prob = cp.Problem(obj, cons)
    try:
        prob.solve(solver=cp.OSQP, verbose=False)
    except Exception:  # noqa: BLE001
        prob.solve(solver=cp.ECOS, verbose=False)

    if w.value is None:
        return {"w": None, "mu": np.nan, "sigma": np.nan, "sharpe": np.nan}

    wv = np.asarray(w.value).ravel()
    wv = np.clip(wv, 0, None)
    wv = wv / wv.sum()
    return port_stats(wv, mu, Sigma, rf)
