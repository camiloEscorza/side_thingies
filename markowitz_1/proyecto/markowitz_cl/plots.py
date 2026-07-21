"""
Gráficos (spec §10). Todo en el plano (sigma, mu) ANUALIZADO y en % anual:
    mu_anual = 12 * mu_mensual ;  sigma_anual = sqrt(12) * sigma_mensual.
Se guardan como PDF vectorial en figuras/ para inyectar al .tex.
"""

from __future__ import annotations
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .config import FIG_DIR

_SQRT12 = np.sqrt(12.0)

# Estilo limpio y consistente (paleta sobria, legible en impresión)
plt.rcParams.update({
    "figure.dpi": 110,
    "font.size": 11,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

C_FRONTIER = "#1f4e79"   # azul frontera irrestricta
C_NOSHORT = "#c55a11"    # naranjo frontera no-short
C_CML = "#548235"        # verde CML
C_ASSETS = "#9aa0a6"     # gris activos individuales
C_GMV = "#7030a0"        # morado GMV
C_TAN = "#c00000"        # rojo tangente
C_TANNS = "#e08a00"      # ambar tangente no-short
C_MKT = "#000000"        # negro mercado VW
C_IPSA = "#2e75b6"       # azul claro IPSA


def _ann_mu(x):
    return np.asarray(x) * 12.0 * 100.0


def _ann_sig(x):
    return np.asarray(x) * _SQRT12 * 100.0


def plot_frontier(est, frontier_un, frontier_ns, gmv, tan, tan_ns, market,
                  rf_monthly, ipsa=None, filename="frontera.pdf"):
    fig, ax = plt.subplots(figsize=(8.2, 6.0))

    # Activos individuales (scatter tenue de fondo)
    ax.scatter(_ann_sig(np.sqrt(np.diag(est["Sigma"]))), _ann_mu(est["mu"]),
               s=18, c=C_ASSETS, alpha=0.55, label="Activos individuales", zorder=1)

    # Frontera irrestricta (hipérbola)
    ax.plot(_ann_sig(frontier_un["sigma"]), _ann_mu(frontier_un["mu"]),
            color=C_FRONTIER, lw=2.0, label="Frontera irrestricta", zorder=3)

    # Frontera no-short (queda dentro de la irrestricta)
    if len(frontier_ns["sigma"]):
        ax.plot(_ann_sig(frontier_ns["sigma"]), _ann_mu(frontier_ns["mu"]),
                color=C_NOSHORT, lw=2.0, ls="--", label="Frontera no-short", zorder=3)

    # CML: mu = rf + S* sigma (en unidades anuales)
    s_month = tan["cml_slope"]
    sig_axis = np.linspace(0, _ann_sig(frontier_un["sigma"]).max() * 1.05, 50)
    rf_ann = ((1 + rf_monthly) ** 12 - 1) * 100.0
    slope_ann = s_month * _SQRT12  # Sharpe anual = Sharpe mensual * sqrt(12)
    ax.plot(sig_axis, rf_ann + slope_ann * sig_axis, color=C_CML, lw=1.6, ls=":",
            label="CML (tangente)", zorder=2)

    # Puntos clave
    ax.scatter(_ann_sig(gmv["sigma"]), _ann_mu(gmv["mu"]), marker="D", s=70,
               c=C_GMV, edgecolors="white", label="GMV", zorder=5)
    ax.scatter(_ann_sig(tan["sigma"]), _ann_mu(tan["mu"]), marker="*", s=230,
               c=C_TAN, edgecolors="white", label="Tangente (short OK)", zorder=6)
    if tan_ns.get("w") is not None:
        ax.scatter(_ann_sig(tan_ns["sigma"]), _ann_mu(tan_ns["mu"]), marker="*", s=200,
                   c=C_TANNS, edgecolors="white", label="Tangente (no-short)", zorder=6)
    ax.scatter(_ann_sig(market["sigma"]), _ann_mu(market["mu"]), marker="s", s=90,
               c=C_MKT, edgecolors="white", label="Mercado VW", zorder=6)
    # rf en el eje
    ax.scatter([0], [rf_ann], marker="o", s=45, c=C_CML, edgecolors="white",
               label=f"rf = {rf_ann:.2f}%", zorder=5)

    if ipsa is not None:
        ax.scatter(_ann_sig(ipsa["sigma"]), _ann_mu(ipsa["mu"]), marker="^", s=90,
                   c=C_IPSA, edgecolors="white", label=f"Índice {ipsa['symbol']}", zorder=6)

    ax.set_xlabel("Volatilidad anual  σ (%)")
    ax.set_ylabel("Retorno esperado anual  μ (%)")
    ax.set_title("Frontera eficiente de Markowitz — universo accionario chileno (IGPA)")
    ax.legend(loc="lower right", fontsize=8.5, framealpha=0.9, ncol=1)

    # Límites de vista basados en frontera + tangente (no en el activo más extremo, que
    # comprimiría todo). Algún activo de volatilidad atípica puede quedar fuera de cuadro.
    front_sig_max = _ann_sig(frontier_un["sigma"]).max()
    x_right = max(front_sig_max, _ann_sig(tan["sigma"])) * 1.30
    y_top = max(_ann_mu(tan["mu"]), _ann_mu(frontier_un["mu"]).max()) * 1.12
    y_bot = min(_ann_mu(frontier_un["mu"]).min(), 0) * 1.10
    ax.set_xlim(0, x_right)
    ax.set_ylim(y_bot, y_top)
    fig.tight_layout()

    path = os.path.join(FIG_DIR, filename)
    fig.savefig(path, format="pdf", bbox_inches="tight")
    plt.close(fig)
    return path


def plot_weights(est, tan, tan_ns, market, top=15, filename="pesos.pdf"):
    """Barras comparando pesos de tangente (short OK), tangente no-short y mercado VW."""
    tickers = [t.replace(".SN", "") for t in est["tickers"]]
    w_tan = tan["w"]
    order = np.argsort(-np.abs(w_tan))[:top]

    labels = [tickers[i] for i in order]
    x = np.arange(len(order))
    width = 0.27

    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.bar(x - width, w_tan[order] * 100, width, label="Tangente (short OK)", color=C_TAN)
    if tan_ns.get("w") is not None:
        ax.bar(x, tan_ns["w"][order] * 100, width, label="Tangente (no-short)", color=C_TANNS)
    ax.bar(x + width, market["w"][order] * 100, width, label="Mercado VW", color=C_MKT)

    ax.axhline(0, color="black", lw=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=8)
    ax.set_ylabel("Peso (%)")
    ax.set_title(f"Pesos por activo (top {top} por |peso| en tangente)")
    ax.legend(fontsize=9)
    fig.tight_layout()

    path = os.path.join(FIG_DIR, filename)
    fig.savefig(path, format="pdf", bbox_inches="tight")
    plt.close(fig)
    return path
