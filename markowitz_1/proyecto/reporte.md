# Resultados — Optimización de Markowitz, mercado accionario chileno (IGPA)

_Generado: 2026-07-18. Ventana de estimación: 2016-08 a 2026-07 (T = 120 meses, N = 34 activos)._

Este documento reporta los resultados numéricos del pipeline. La derivación matemática está en `markowitz_derivacion.tex` (ecuaciones 1–4); aquí solo se implementan y aplican.

## 1. Universo y filtros

- Universo candidato (lista curada de nemos chilenos líquidos mapeados a `.SN` de Yahoo Finance; ver `data/universe.py`): **75** tickers.
- Descargas fallidas (ticker inexistente / sin datos en yfinance): **14** — BICECORP, SECURITY, CONSORCIO, BOLSA, CENCOSHOPP, MULTIX, AUSTRALIS, ECHEVERRIA, ORO_BLANCO, INVEXANS, NUEVAPOLAR, BANMEDICA, CLINICALCONDES, MULTIFOODS.
- Con datos descargados: **61**.
- Tras filtro de inclusión (≥ 36 meses de historia): **61** (botados 0).
- Tras filtro de liquidez (dollar-volume decil inferior + staleness): **37** (botados 24).
- Panel de estimación balanceado final: **N = 34** activos, **T = 120** meses (tope 10 años).

  - Botados por liquidez: AESANDES, BLUMAR, CAMANCHACA, CINTAC, EMBONOR-B, ENAEX, FORUS, GASCO, HITES, IANSA, INDISA, MASISA, MELON, MINERA, MOLLER, MOLYMET, NORTEGRAN, PAZ, PUCOBRE, SK, SMSAAM, SOQUICOM, TRICOT, WATTS.
  - Activos en la estimación: CHILE, BSANTANDER, BCI, ITAUCL, ILC, SQM-B, CAP, CMPC, COPEC, FALABELLA, CENCOSUD, RIPLEY, PARAUCO, CCU, ANDINA-B, CONCHATORO, ENELCHILE, ENELAM, ENELGXCH, COLBUN, ECL, AGUAS-A, IAM, ENTEL, SONDA, VAPORES, LTM, SALFACORP, BESALCO, SOCOVESA, QUINENCO, ANTARCHILE, INVERCAP, ZOFRI.

## 2. Tasa libre de riesgo

- rf anual = **4.50%**, rf mensual = **0.3675%** (mensualización `(1+r)^(1/12)-1`).
- Fuente: TPM BCCh (indicadores diarios BDE), 4.50% anual, consultado 2026-07-18.

## 3. Constantes de la frontera (definiciones del `.tex`)

| Constante | Valor (mensual) |
|---|---|
| A = 1ᵀΣ⁻¹μ | 13.478734 |
| B = μᵀΣ⁻¹μ | 0.524049 |
| C = 1ᵀΣ⁻¹1 | 1453.760492 |
| D = BC − A² | 580.165070 |

## 4. Estimación de Σ y shrinkage

- cond(Σ) muestral = 338.1; cond(Σ) usada = 338.1.
- Shrinkage Ledoit-Wolf: **NO** (auto: no requerido (cond(Sigma)=338.1, T/N=3.53)); intensidad δ = 0.000.

## 5. Portafolios clave (anualizados)

| Portafolio | μ anual (%) | σ anual (%) | Sharpe anual |
|---|---|---|---|
| GMV | 11.13 | 9.09 | 0.739 |
| **Tangente (short OK)** | 69.98 | 28.39 | **2.310** |
| Tangente (no-short) | 20.08 | 15.79 | 0.992 |
| Mercado VW | 14.67 | 19.64 | 0.523 |

- Portafolio de mercado VW: construido con 34 activos con marketCap disponible.

## 6. Pesos (top 15 por |peso| en la tangente)

| Activo | Tangente short OK (%) | Tangente no-short (%) | Mercado VW (%) |
|---|---|---|---|
| CHILE | +80.97 | 30.91 | 11.04 |
| ZOFRI | +75.52 | 27.19 | 0.13 |
| IAM | -67.53 | 0.00 | 0.53 |
| SONDA | -66.53 | 0.00 | 0.16 |
| ITAUCL | -63.56 | 0.00 | 2.59 |
| QUINENCO | +48.51 | 12.98 | 4.12 |
| CCU | -45.09 | 0.00 | 1.12 |
| BCI | +42.83 | 0.00 | 7.92 |
| ILC | +38.50 | 5.27 | 1.23 |
| ENTEL | -34.25 | 0.00 | 0.64 |
| BESALCO | +28.10 | 0.00 | 0.41 |
| SQM-B | +26.12 | 6.61 | 10.84 |
| ENELAM | -26.08 | 0.00 | 5.02 |
| ANTARCHILE | -25.19 | 0.00 | 1.96 |
| ENELGXCH | +22.26 | 0.00 | 2.63 |

(Tabla completa en `outputs/pesos.csv`.)

## 7. Comparación de Sharpe y caveat in-sample

- Sharpe anual tangente (short OK): **2.310** vs mercado VW: **0.523** (ratio 4.42×).
- Sharpe anual tangente no-short: **0.992** vs mercado VW: **0.523**.

> **Caveat in-sample (spec §9).** Estos resultados son *in-sample* (modo simple, `out_of_sample='simple'`): μ, Σ y los pesos se estiman y se evalúan en la MISMA ventana. La tangente domina al mercado casi por construcción, porque se ajusta al ruido muestral de esa ventana (sesgo de optimización). Los Sharpes de la tangente son cotas superiores optimistas y NO deben leerse como performance esperada fuera de muestra. Para una comparación con significado económico habría que estimar en `[t0, t_split]` y evaluar el Sharpe realizado en `[t_split, T]` (modo split, dejado como flag no activado).

## 8. Figuras

- **Frontera eficiente, CML y portafolios**: `figuras/frontera.pdf`
- **Pesos por activo (tangente vs mercado)**: `figuras/pesos.pdf`
