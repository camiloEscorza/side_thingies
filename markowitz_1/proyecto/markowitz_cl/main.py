"""
Orquestador del pipeline (spec, "Orden de ejecución"):

  1. universe   -> nemos candidatos + tickers .SN
  2. prices     -> diario + mensual, retornos simples
  3. liquidity  -> filtro inclusión (36m) + liquidez (dollar-volume + staleness)
  4. estimation -> ventana común, mu, Sigma (+ shrinkage), A/B/C/D
  5. riskfree   -> rf mensual
  6. optimize   -> frontera + tangente + QP no-short
  7. market     -> portafolio VW
  8. plots      -> figuras
  9. report     -> resultados.tex + reporte.md

Ejecutar:  .venv/bin/python -m markowitz_cl.main
"""

from __future__ import annotations
import sys

from . import config
from .data.universe import build_universe
from .data import prices as P
from .data.liquidity import apply_filters
from .data.riskfree import get_riskfree
from .estimation import build_estimation_panel, estimate
from . import optimize as O
from . import market as M
from . import plots as PL
from .report import build_reports


def run(no_market_net: bool = False) -> dict:
    print("=" * 78)
    print("PIPELINE MARKOWITZ — MERCADO ACCIONARIO CHILENO (IGPA)")
    print("=" * 78)

    # 1. Universo
    universe = build_universe()
    print(f"\n[1] Universo candidato: {len(universe)} tickers .SN")

    # 2. Precios
    print("\n[2] Descargando precios (yfinance, diario)...")
    data, failed_download = P.download_prices(universe)
    print(f"    OK: {len(data)} tickers con datos; fallaron {len(failed_download)}: "
          f"{[t.replace('.SN','') for t in failed_download]}")

    monthly_px = P.monthly_adj_close(data)
    monthly_ret = P.monthly_returns(monthly_px)
    daily_close, daily_vol = P.daily_close_volume(data)

    # 3-4. Filtros (inclusión + liquidez)
    print("\n[3] Filtros de inclusión (36m) + liquidez...")
    survivors, flog = apply_filters(monthly_ret, daily_close, daily_vol)
    if len(survivors) < 10:
        print(f"    [error] muy pocos sobrevivientes ({len(survivors)}); abortando.")
        sys.exit(1)

    # 4. Ventana común + estimación
    print("\n[4] Construyendo panel de estimación y estimando mu/Sigma...")
    panel = build_estimation_panel(monthly_ret, survivors)
    est = estimate(panel)
    print(f"    Panel: N={est['N']}, T={est['T']} "
          f"({est['window_start'].date()} a {est['window_end'].date()})")
    print(f"    A={est['A']:.5f} B={est['B']:.5f} C={est['C']:.5f} D={est['D']:.5f}")
    print(f"    cond(Sigma): muestral={est['cond_sample']:.1f}, usada={est['cond_used']:.1f}")
    print(f"    shrinkage: {est['use_shrinkage']} ({est['shrinkage_reason']}), "
          f"delta={est['shrinkage_intensity']:.3f}")

    # 5. Risk-free
    rf = get_riskfree()
    print(f"\n[5] rf anual={rf['rf_annual']*100:.2f}%  rf mensual={rf['rf_monthly']*100:.4f}%")

    # 6. Optimización
    print("\n[6] Optimizando: frontera irrestricta, GMV, tangente, QP no-short...")
    gmv = O.gmv_portfolio(est)
    tan = O.tangency_portfolio(est, rf["rf_monthly"])  # trae w, mu, sigma, sharpe(=S*), cml_slope
    # Grilla que cubre también la tangente y el GMV, para que la hipérbola los contenga.
    mu_grid = O.make_mu_grid(est, extra_mu=[tan["mu"], gmv["mu"]])
    frontier_un = O.frontier_unconstrained(est, mu_grid)
    frontier_ns = O.frontier_noshort(est, mu_grid)
    tan_ns = O.tangency_noshort(est, rf["rf_monthly"])
    print(f"    Frontera no-short: {len(frontier_ns['sigma'])}/{len(mu_grid)} puntos resueltos.")
    print(f"    Sharpe mensual tangente short={tan['sharpe']:.4f}, "
          f"no-short={tan_ns.get('sharpe', float('nan')):.4f}")

    # 7. Mercado VW
    print("\n[7] Portafolio de mercado value-weighted (marketCap de yfinance)...")
    market = M.market_portfolio(est, rf["rf_monthly"])
    print(f"    VW con {market['n_in_vw']} activos; Sharpe mensual={market['sharpe']:.4f}")
    ipsa = M.ipsa_reference()

    # 8. Gráficos
    print("\n[8] Generando figuras...")
    p_front = PL.plot_frontier(est, frontier_un, frontier_ns, gmv, tan, tan_ns, market,
                               rf["rf_monthly"], ipsa=ipsa)
    p_w = PL.plot_weights(est, tan, tan_ns, market)
    figs = {"Frontera eficiente, CML y portafolios": p_front,
            "Pesos por activo (tangente vs mercado)": p_w}
    print(f"    {p_front}\n    {p_w}")

    # 9. Reporte
    print("\n[9] Generando reporte (resultados.tex + reporte.md)...")
    res = {
        "est": est, "rf": rf, "gmv": gmv, "tan": tan, "tan_ns": tan_ns,
        "market": market, "filter_log": flog, "ipsa": ipsa, "figs": figs,
        "failed_download": failed_download, "project_dir": config.PROJECT_DIR,
        "n_universe": len(universe),
        "frontier_un": frontier_un, "frontier_ns": frontier_ns,
    }
    paths = build_reports(res)
    print(f"    {paths['tex']}\n    {paths['md']}")

    print("\n" + "=" * 78)
    print("PIPELINE COMPLETO.")
    print("=" * 78)
    return res


if __name__ == "__main__":
    run()
