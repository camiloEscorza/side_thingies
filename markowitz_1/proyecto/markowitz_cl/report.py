"""
Generación del reporte de resultados (spec §11, y decisión del usuario):
  - resultados.tex : sección de resultados en LaTeX, pensada para \\input o anexar al
    markowitz_derivacion.tex original. El usuario lo compilará con su propio TeX Live.
  - reporte.md     : el mismo contenido en Markdown, legible directamente sin compilar nada.

NO se compila LaTeX aquí (no hay pdflatex en esta máquina).
"""

from __future__ import annotations
import os
import numpy as np
import pandas as pd

from .config import PROJECT_DIR, MAX_ESTIMATION_YEARS, MIN_MONTHS_HISTORY, OUT_OF_SAMPLE

_SQRT12 = np.sqrt(12.0)


def _ann_mu(m):
    return m * 12.0 * 100.0


def _ann_sig(m):
    return m * _SQRT12 * 100.0


def _ann_sharpe(m):
    return m * _SQRT12


def _weights_table(est, tan, tan_ns, market, top=15):
    tickers = [t.replace(".SN", "") for t in est["tickers"]]
    w_t, w_ns = tan["w"], tan_ns.get("w")
    w_m = market["w"]
    order = np.argsort(-np.abs(w_t))[:top]
    rows = []
    for i in order:
        rows.append((
            tickers[i],
            w_t[i] * 100,
            (w_ns[i] * 100 if w_ns is not None else float("nan")),
            w_m[i] * 100,
        ))
    return rows


def _fmt(x, d=2):
    return f"{x:.{d}f}" if x == x else "--"  # NaN-safe


# ----------------------------------------------------------------------------------------
def build_reports(res: dict) -> dict[str, str]:
    est = res["est"]
    rf = res["rf"]
    gmv, tan, tan_ns, market = res["gmv"], res["tan"], res["tan_ns"], res["market"]
    flog = res["filter_log"]
    ipsa = res.get("ipsa")
    figs = res["figs"]

    wt_rows = _weights_table(est, tan, tan_ns, market)

    # Sharpes anualizados
    sh_tan = _ann_sharpe(tan["sharpe"])
    sh_tan_ns = _ann_sharpe(tan_ns["sharpe"]) if tan_ns.get("w") is not None else float("nan")
    sh_mkt = _ann_sharpe(market["sharpe"])

    md = _markdown(res, est, rf, gmv, tan, tan_ns, market, flog, ipsa, figs,
                   wt_rows, sh_tan, sh_tan_ns, sh_mkt)
    tex = _latex(res, est, rf, gmv, tan, tan_ns, market, flog, ipsa, figs,
                 wt_rows, sh_tan, sh_tan_ns, sh_mkt)

    md_path = os.path.join(PROJECT_DIR, "reporte.md")
    tex_path = os.path.join(PROJECT_DIR, "resultados.tex")
    with open(md_path, "w") as f:
        f.write(md)
    with open(tex_path, "w") as f:
        f.write(tex)

    # También exportar tabla de pesos completa a CSV
    _export_weights_csv(est, tan, tan_ns, market)
    return {"md": md_path, "tex": tex_path}


def _export_weights_csv(est, tan, tan_ns, market):
    tickers = [t.replace(".SN", "") for t in est["tickers"]]
    df = pd.DataFrame({
        "ticker": tickers,
        "w_tangente_short": tan["w"],
        "w_tangente_noshort": (tan_ns["w"] if tan_ns.get("w") is not None else np.nan),
        "w_mercado_vw": market["w"],
    }).sort_values("w_tangente_short", ascending=False)
    df.to_csv(os.path.join(PROJECT_DIR, "outputs", "pesos.csv"), index=False)


# ----------------------------------------------------------------------------------------
def _markdown(res, est, rf, gmv, tan, tan_ns, market, flog, ipsa, figs,
              wt_rows, sh_tan, sh_tan_ns, sh_mkt) -> str:
    L = []
    a = L.append
    a("# Resultados — Optimización de Markowitz, mercado accionario chileno (IGPA)\n")
    a(f"_Generado: {pd.Timestamp.today().strftime('%Y-%m-%d')}. "
      f"Ventana de estimación: {est['window_start'].strftime('%Y-%m')} a "
      f"{est['window_end'].strftime('%Y-%m')} (T = {est['T']} meses, N = {est['N']} activos)._\n")
    a("Este documento reporta los resultados numéricos del pipeline. La derivación matemática "
      "está en `markowitz_derivacion.tex` (ecuaciones 1–4); aquí solo se implementan y aplican.\n")

    a("## 1. Universo y filtros\n")
    a(f"- Universo candidato (lista curada de nemos chilenos líquidos mapeados a `.SN` de Yahoo "
      f"Finance; ver `data/universe.py`): **{res.get('n_universe', flog['n_candidates'])}** tickers.")
    a(f"- Descargas fallidas (ticker inexistente / sin datos en yfinance): "
      f"**{len(res['failed_download'])}** — {', '.join(t.replace('.SN','') for t in res['failed_download']) or 'ninguna'}.")
    a(f"- Con datos descargados: **{flog['n_candidates']}**.")
    a(f"- Tras filtro de inclusión (≥ {MIN_MONTHS_HISTORY} meses de historia): "
      f"**{flog['n_after_inclusion']}** (botados {len(flog['dropped_inclusion'])}).")
    a(f"- Tras filtro de liquidez (dollar-volume decil inferior + staleness): "
      f"**{flog['n_after_liquidity']}** (botados {len(flog['dropped_liquidity'])}).")
    a(f"- Panel de estimación balanceado final: **N = {est['N']}** activos, **T = {est['T']}** meses "
      f"(tope {MAX_ESTIMATION_YEARS} años).\n")
    if flog["dropped_liquidity"]:
        a(f"  - Botados por liquidez: {', '.join(t.replace('.SN','') for t in flog['dropped_liquidity'])}.")
    if flog["dropped_inclusion"]:
        a(f"  - Botados por inclusión: {', '.join(t.replace('.SN','') for t in flog['dropped_inclusion'])}.")
    # activos en estimación
    a(f"  - Activos en la estimación: {', '.join(t.replace('.SN','') for t in est['tickers'])}.\n")

    a("## 2. Tasa libre de riesgo\n")
    a(f"- rf anual = **{rf['rf_annual']*100:.2f}%**, rf mensual = **{rf['rf_monthly']*100:.4f}%** "
      f"(mensualización `(1+r)^(1/12)-1`).")
    a(f"- Fuente: {rf['source']}.\n")

    a("## 3. Constantes de la frontera (definiciones del `.tex`)\n")
    a("| Constante | Valor (mensual) |")
    a("|---|---|")
    a(f"| A = 1ᵀΣ⁻¹μ | {est['A']:.6f} |")
    a(f"| B = μᵀΣ⁻¹μ | {est['B']:.6f} |")
    a(f"| C = 1ᵀΣ⁻¹1 | {est['C']:.6f} |")
    a(f"| D = BC − A² | {est['D']:.6f} |\n")

    a("## 4. Estimación de Σ y shrinkage\n")
    a(f"- cond(Σ) muestral = {est['cond_sample']:.1f}; cond(Σ) usada = {est['cond_used']:.1f}.")
    a(f"- Shrinkage Ledoit-Wolf: **{'SÍ' if est['use_shrinkage'] else 'NO'}** "
      f"({est['shrinkage_reason']}); intensidad δ = {est['shrinkage_intensity']:.3f}.\n")

    a("## 5. Portafolios clave (anualizados)\n")
    a("| Portafolio | μ anual (%) | σ anual (%) | Sharpe anual |")
    a("|---|---|---|---|")
    a(f"| GMV | {_ann_mu(gmv['mu']):.2f} | {_ann_sig(gmv['sigma']):.2f} | "
      f"{_ann_sharpe((gmv['mu']-rf['rf_monthly'])/gmv['sigma']):.3f} |")
    a(f"| **Tangente (short OK)** | {_ann_mu(tan['mu']):.2f} | {_ann_sig(tan['sigma']):.2f} | "
      f"**{sh_tan:.3f}** |")
    if tan_ns.get("w") is not None:
        a(f"| Tangente (no-short) | {_ann_mu(tan_ns['mu']):.2f} | {_ann_sig(tan_ns['sigma']):.2f} | "
          f"{sh_tan_ns:.3f} |")
    a(f"| Mercado VW | {_ann_mu(market['mu']):.2f} | {_ann_sig(market['sigma']):.2f} | {sh_mkt:.3f} |")
    if ipsa is not None:
        a(f"| Índice {ipsa['symbol']} (ref.) | {_ann_mu(ipsa['mu']):.2f} | {_ann_sig(ipsa['sigma']):.2f} | "
          f"{_ann_sharpe((ipsa['mu']-rf['rf_monthly'])/ipsa['sigma']):.3f} |")
    a("")
    a(f"- Portafolio de mercado VW: construido con {market['n_in_vw']} activos con marketCap "
      f"disponible" + (f"; sin mcap (excluidos del VW): "
      f"{', '.join(t.replace('.SN','') for t in market['missing_mcap'])}." if market["missing_mcap"] else "."))

    a("\n## 6. Pesos (top 15 por |peso| en la tangente)\n")
    a("| Activo | Tangente short OK (%) | Tangente no-short (%) | Mercado VW (%) |")
    a("|---|---|---|---|")
    for name, wt, wns, wm in wt_rows:
        a(f"| {name} | {wt:+.2f} | {_fmt(wns)} | {wm:.2f} |")
    a("\n(Tabla completa en `outputs/pesos.csv`.)\n")

    a("## 7. Comparación de Sharpe y caveat in-sample\n")
    a(f"- Sharpe anual tangente (short OK): **{sh_tan:.3f}** vs mercado VW: **{sh_mkt:.3f}** "
      f"(ratio {sh_tan/sh_mkt:.2f}×).")
    if tan_ns.get("w") is not None:
        a(f"- Sharpe anual tangente no-short: **{sh_tan_ns:.3f}** vs mercado VW: **{sh_mkt:.3f}**.")
    a("")
    a("> **Caveat in-sample (spec §9).** Estos resultados son *in-sample* (modo simple, "
      f"`out_of_sample={OUT_OF_SAMPLE!r}`): μ, Σ y los pesos se estiman y se evalúan en la MISMA "
      "ventana. La tangente domina al mercado casi por construcción, porque se ajusta al ruido "
      "muestral de esa ventana (sesgo de optimización). Los Sharpes de la tangente son cotas "
      "superiores optimistas y NO deben leerse como performance esperada fuera de muestra. Para "
      "una comparación con significado económico habría que estimar en `[t0, t_split]` y evaluar "
      "el Sharpe realizado en `[t_split, T]` (modo split, dejado como flag no activado).\n")

    a("## 8. Figuras\n")
    for name, path in figs.items():
        rel = os.path.relpath(path, PROJECT_DIR)
        a(f"- **{name}**: `{rel}`")
    a("")
    return "\n".join(L)


# ----------------------------------------------------------------------------------------
def _latex(res, est, rf, gmv, tan, tan_ns, market, flog, ipsa, figs,
           wt_rows, sh_tan, sh_tan_ns, sh_mkt) -> str:
    def esc(s):
        return s.replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")

    L = []
    a = L.append
    a("% =====================================================================")
    a("% Sección de RESULTADOS generada automáticamente por markowitz_cl/report.py")
    a("% Para incluir en markowitz_derivacion.tex:  \\input{resultados.tex}")
    a("% Requiere en el preámbulo: \\usepackage{graphicx} y \\usepackage{booktabs}.")
    a("% Los paths de figuras son relativos a este archivo (proyecto/). Si compilas el")
    a("% documento principal desde otro directorio, agrega en el preámbulo:")
    a("%     \\graphicspath{{./}{proyecto/}}")
    a("% =====================================================================")
    a(r"\section{Resultados empíricos: mercado accionario chileno (IGPA)}")
    a("")
    a(f"La estimación usa una ventana mensual de {est['T']} meses "
      f"({est['window_start'].strftime('%Y-%m')} a {est['window_end'].strftime('%Y-%m')}) "
      f"sobre $N={est['N']}$ activos sobrevivientes de los filtros de inclusión y liquidez. "
      "Los retornos son simples; la optimización es mensual y la anualización "
      r"($\mu_{a}=12\mu_m$, $\sigma_a=\sqrt{12}\,\sigma_m$) se aplica solo al reportar.")
    a("")

    a(r"\subsection{Universo y filtros}")
    a(r"\begin{itemize}")
    a(rf"\item Universo candidato: {res.get('n_universe', flog['n_candidates'])} nemos chilenos "
      r"líquidos (lista curada, mapeados a \texttt{.SN} de Yahoo Finance).")
    a(rf"\item Descargas fallidas: {len(res['failed_download'])}; con datos: {flog['n_candidates']}.")
    a(rf"\item Tras inclusión ($\ge {MIN_MONTHS_HISTORY}$ meses): {flog['n_after_inclusion']}.")
    a(rf"\item Tras liquidez (dollar-volume decil inferior + staleness): {flog['n_after_liquidity']}.")
    a(rf"\item Panel de estimación balanceado: $N={est['N']}$, $T={est['T']}$ "
      rf"(tope {MAX_ESTIMATION_YEARS} años).")
    a(r"\end{itemize}")
    a("")

    a(r"\subsection{Tasa libre de riesgo y constantes}")
    a(rf"Se usa $r_f = {rf['rf_annual']*100:.2f}\%$ anual "
      rf"($r_f^{{(m)}} = {rf['rf_monthly']*100:.4f}\%$ mensual, "
      r"$(1+r)^{1/12}-1$). Fuente: " + esc(rf["source"]) + ".")
    a("")
    a(r"\begin{center}\begin{tabular}{lr}")
    a(r"\toprule Constante & Valor (mensual) \\ \midrule")
    a(rf"$A=\mathbf{{1}}^\top\Sigma^{{-1}}\mu$ & {est['A']:.6f} \\")
    a(rf"$B=\mu^\top\Sigma^{{-1}}\mu$ & {est['B']:.6f} \\")
    a(rf"$C=\mathbf{{1}}^\top\Sigma^{{-1}}\mathbf{{1}}$ & {est['C']:.6f} \\")
    a(rf"$D=BC-A^2$ & {est['D']:.6f} \\")
    a(r"\bottomrule\end{tabular}\end{center}")
    a("")
    a(rf"Condicionamiento: $\mathrm{{cond}}(\Sigma)_{{\text{{muestral}}}}={est['cond_sample']:.1f}$, "
      rf"$\mathrm{{cond}}(\Sigma)_{{\text{{usada}}}}={est['cond_used']:.1f}$. "
      rf"Shrinkage Ledoit--Wolf: {'sí' if est['use_shrinkage'] else 'no'} "
      rf"($\delta={est['shrinkage_intensity']:.3f}$; " + esc(est['shrinkage_reason']) + ").")
    a("")

    a(r"\subsection{Portafolios clave (anualizados)}")
    a(r"\begin{center}\begin{tabular}{lrrr}")
    a(r"\toprule Portafolio & $\mu_a$ (\%) & $\sigma_a$ (\%) & Sharpe$_a$ \\ \midrule")
    a(rf"GMV & {_ann_mu(gmv['mu']):.2f} & {_ann_sig(gmv['sigma']):.2f} & "
      rf"{_ann_sharpe((gmv['mu']-rf['rf_monthly'])/gmv['sigma']):.3f} \\")
    a(rf"Tangente (short OK) & {_ann_mu(tan['mu']):.2f} & {_ann_sig(tan['sigma']):.2f} & "
      rf"\textbf{{{sh_tan:.3f}}} \\")
    if tan_ns.get("w") is not None:
        a(rf"Tangente (no-short) & {_ann_mu(tan_ns['mu']):.2f} & {_ann_sig(tan_ns['sigma']):.2f} & "
          rf"{sh_tan_ns:.3f} \\")
    a(rf"Mercado VW & {_ann_mu(market['mu']):.2f} & {_ann_sig(market['sigma']):.2f} & {sh_mkt:.3f} \\")
    if ipsa is not None:
        a(rf"Índice {esc(ipsa['symbol'])} (ref.) & {_ann_mu(ipsa['mu']):.2f} & "
          rf"{_ann_sig(ipsa['sigma']):.2f} & "
          rf"{_ann_sharpe((ipsa['mu']-rf['rf_monthly'])/ipsa['sigma']):.3f} \\")
    a(r"\bottomrule\end{tabular}\end{center}")
    a("")

    a(r"\subsection{Pesos (top 15 por $|w|$ en la tangente)}")
    a(r"\begin{center}\begin{tabular}{lrrr}")
    a(r"\toprule Activo & Tan.\ short OK (\%) & Tan.\ no-short (\%) & Mercado VW (\%) \\ \midrule")
    for name, wt, wns, wm in wt_rows:
        a(rf"{esc(name)} & {wt:+.2f} & {_fmt(wns)} & {wm:.2f} \\")
    a(r"\bottomrule\end{tabular}\end{center}")
    a("")

    a(r"\subsection{Comparación y caveat in-sample}")
    a(rf"El Sharpe anual de la tangente (short OK) es {sh_tan:.3f} frente a {sh_mkt:.3f} del "
      rf"mercado value-weighted (${sh_tan/sh_mkt:.2f}\times$). ")
    a(r"\textbf{Advertencia (in-sample).} Estos números son in-sample: $\mu,\Sigma$ y los pesos se "
      r"estiman y evalúan en la misma ventana, de modo que la tangente domina al mercado casi por "
      r"construcción (sobreajuste al ruido muestral). Los Sharpes de la tangente son cotas superiores "
      r"optimistas y no representan desempeño esperado fuera de muestra. Una evaluación honesta "
      r"requeriría estimar en $[t_0,t_{\text{split}}]$ y medir el Sharpe realizado en "
      r"$[t_{\text{split}},T]$ (modo split, no activado en esta corrida).")
    a("")

    a(r"\subsection{Figuras}")
    for name, path in figs.items():
        rel = os.path.relpath(path, res.get("project_dir", PROJECT_DIR))
        a(r"\begin{figure}[h]\centering")
        a(rf"\includegraphics[width=0.9\textwidth]{{{rel}}}")
        a(rf"\caption{{{esc(name)}}}")
        a(r"\end{figure}")
    a("")
    return "\n".join(L)
