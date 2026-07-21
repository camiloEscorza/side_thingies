# Optimización de Markowitz — Bolsa chilena (IGPA)

Spec para ejecutar en terminal con Claude Code. Objetivo: construir la frontera eficiente
del universo accionario chileno, obtener el portafolio tangente (con y sin short), y
compararlo contra un portafolio de mercado value-weighted construido con el mismo universo.

La derivación matemática ya está escrita en `markowitz_derivacion.tex` — no rederivar, solo
implementar y citar cuando corresponda en el reporte final.

---

## 0. Convenciones que NO se negocian

Estas decisiones ya están tomadas; respétalas en toda la implementación:

- **Retornos simples**, no logarítmicos (los log no agregan bien en la sección transversal al ponderar).
- **Frecuencia mensual** para media y volatilidad. Precios diarios solo para el filtro de liquidez.
- **Anualización solo para reportar** ($\mu_{anual} = 12\mu_m$, $\sigma_{anual} = \sqrt{12}\,\sigma_m$).
  Toda la optimización se hace en unidades mensuales.
- **Filtro de inclusión**: ≥ 36 meses de historia con datos válidos.
- **Ventana de estimación**: distinta del filtro. Usar el historial común más largo disponible,
  con tope configurable (default 10 años). NO estimar con solo 36 meses — con N grande la Σ
  muestral queda mal condicionada.
- **rf**: tasa mensualizada del instrumento nominal más corto del gobierno (PDBC o TPM como proxy),
  serie más reciente. Mensualizar con $(1+r)^{1/12}-1$, **no** $r/12$.

---

## 1. Estructura de módulos

Replica el estilo modular de `finjobs`. Sugerencia de layout:

```
markowitz_cl/
├── config.py           # universo, ventanas, umbrales de liquidez, rf source
├── data/
│   ├── universe.py     # construcción del universo IGPA + tickers .SN
│   ├── prices.py       # descarga yfinance, adj close, resample mensual
│   ├── liquidity.py    # filtro de liquidez (dollar volume + staleness)
│   └── riskfree.py     # rf desde BCCh (PDBC/TPM), mensualización
├── estimation.py       # μ, Σ muestrales; opción shrinkage Ledoit-Wolf
├── optimize.py         # frontera analítica + tangente + QP no-short
├── market.py           # portafolio de mercado value-weighted
├── plots.py            # frontera, CML, puntos, comparación
├── report.py           # inyecta resultados numéricos al .tex y compila
└── main.py             # orquesta todo
```

---

## 2. Universo (`universe.py`)

- Target: **IGPA amplio** (más nombres que el IPSA-30; más cercano a "el mercado").
- No existe una base estándar trivial de scrapear para la composición exacta del IGPA. Opciones,
  en orden de preferencia:
  1. Lista de tickers de la Bolsa de Santiago (ver si hay CSV/página estable). Si la scrapeas,
     documenta la fecha de snapshot (la composición cambia).
  2. Fallback pragmático: partir de una lista curada de ~60–80 nemos chilenos líquidos conocidos
     y dejar que el **filtro de liquidez** haga el trabajo de recorte. Para un ejercicio esto es
     perfectamente defendible.
- Mapear cada nemo a su ticker de yfinance con sufijo `.SN` (ej. `SQM-B.SN`, `FALABELLA.SN`,
  `CHILE.SN`, `COPEC.SN`, `CENCOSUD.SN`). **Verificar cada ticker** — algunos nemos no calzan
  1:1 con yfinance (series B, guiones). Loggear los que fallen la descarga.

---

## 3. Precios (`prices.py`)

- `yfinance`, período = ventana + colchón. Bajar diario (para liquidez) y derivar mensual.
- Usar **`Adj Close`** (incorpora dividendos y splits → total return). NO usar `Close`.
- Resample mensual: último día hábil del mes (`.resample('ME').last()`).
- Retornos mensuales simples: `prices.pct_change().dropna()`.
- Manejar tickers con historia parcial: no forzar dropna global agresivo antes de aplicar el
  filtro de inclusión, o botas activos válidos. Estrategia: aplicar filtro de 36m primero,
  luego recortar a la ventana común de los sobrevivientes.

---

## 4. Filtro de liquidez (`liquidity.py`)

Sobre datos **diarios**, ventana trailing (default últimos 24 meses):

1. **Dollar volume medio diario** = `mean(Close × Volume)`. Botar el decil inferior
   (umbral configurable). Acciones con volumen bajo tienen precios stale que sesgan σ a la baja.
2. **Fracción de días con retorno cero** (staleness proxy). Botar las que superen ~25–30%.
3. (Opcional, si quieres afinar) **Amihud illiquidity** = `mean(|r_d| / dollar_volume_d)`;
   botar el decil superior. No es necesario para el ejercicio.

Output: lista de nemos que pasan inclusión (36m) **y** liquidez. Loggear cuántos entran/salen
en cada etapa (transparencia para el reporte).

---

## 5. Risk-free (`riskfree.py`)

- Fuente: Base de Datos Estadísticos del BCCh (BDE). Serie objetivo: PDBC (cero cupón corto) o,
  como proxy limpio, la TPM. Ambas nominales — correcto, porque los retornos accionarios están en
  pesos nominales. NO usar bonos en UF (reales) ni BTU.
- Si la API/scraping del BCCh es fricción: fallback manual con el último dato publicado, hardcodeado
  en `config.py` con su fecha. Para el ejercicio basta un escalar reciente.
- Mensualizar: `rf_m = (1 + rf_anual)**(1/12) - 1`.

---

## 6. Estimación (`estimation.py`)

- `mu = returns.mean()` (vector N×1, mensual).
- `Sigma = returns.cov()` (N×N muestral).
- **Chequear condicionamiento**: `np.linalg.cond(Sigma)`. Si sale enorme (>~1e4) o T no es
  cómodo respecto de N, activar **Ledoit-Wolf shrinkage** (`sklearn.covariance.LedoitWolf`).
  Exponer flag `use_shrinkage` en config. Reportar cuál se usó.
- Guardar A, B, C, D (las constantes del `.tex`) para reusar en optimize y en el reporte.

---

## 7. Optimización (`optimize.py`)

Implementar las fórmulas cerradas del `.tex` (ecuaciones 1–4) para el caso **sin restricción**:

- Constantes: `A = 1'Σ⁻¹μ`, `B = μ'Σ⁻¹μ`, `C = 1'Σ⁻¹1`, `D = BC − A²`.
- Frontera: `σ²(μ_p) = (C μ_p² − 2A μ_p + B)/D` sobre una grilla de μ_p.
- GMV: `w_gmv = Σ⁻¹1 / (1'Σ⁻¹1)`.
- Tangente: `w_tan = Σ⁻¹(μ − rf·1) / (1'Σ⁻¹(μ − rf·1))`.
- CML: pendiente `S* = sqrt((μ−rf1)'Σ⁻¹(μ−rf1))`.

Caso **con no-short** (QP, sin fórmula cerrada):

- Resolver `min ½w'Σw s.a. w'μ=μ_p, w'1=1, w≥0` con `cvxpy` (o `scipy.optimize` SLSQP) barriendo μ_p.
- Tangente no-short: maximizar Sharpe directamente sujeto a `w≥0, w'1=1` (o barrer la frontera QP
  y tomar el punto de máximo Sharpe).
- La frontera no-short queda **dentro** de la irrestricta; graficarlas juntas.

Entregar ambos vectores de pesos (con y sin short) en una tabla ordenada por peso.

---

## 8. Portafolio de mercado (`market.py`)

- Construir **value-weighted del propio universo**: `w_i = mcap_i / Σ mcap_j`.
- Market cap desde `yfinance` (`.info['marketCap']`) o shares outstanding × precio. Snapshot con fecha.
- Este es el portafolio de mercado "honesto" para la comparación: está *dentro* de tu frontera y
  la comparación es interna y consistente.
- **Cross-check externo opcional**: bajar el IPSA (`^IPSA` en yfinance si existe) o IGPA como serie
  de referencia y ubicar su (σ, μ) en el gráfico. NO es "el" mercado teórico, solo referencia visual.

---

## 9. Caveat in-sample (importante, decidir modo)

La tangente estimada y evaluada en la misma ventana domina al mercado casi por construcción
(se ajusta al ruido de esa muestra). Dos modos, exponer flag `out_of_sample` en config:

- **Modo simple** (default): todo in-sample, pero el reporte incluye un párrafo explícito
  advirtiendo el sesgo. Suficiente para un ejercicio.
- **Modo split**: estimar en `[t0, t_split]`, evaluar Sharpe realizado de tangente vs mercado en
  `[t_split, T]`. Más honesto; da un contraste que sí significa algo.

---

## 10. Gráficos (`plots.py`)

- Frontera irrestricta (hipérbola) + frontera no-short, en plano (σ, μ) **anualizado**.
- CML tangente a la frontera irrestricta.
- Puntos marcados: GMV, tangente (con y sin short), portafolio de mercado VW, y activos
  individuales (scatter tenue de fondo).
- Cross-check: punto del IPSA/IGPA si se bajó.
- Estética limpia, ejes en % anual. Guardar como PDF vectorial para inyectar al `.tex`.

---

## 11. Reporte (`report.py`)

- Tomar `markowitz_derivacion.tex` (la teoría, ya lista) y **anexar** una sección de resultados:
  tabla de constantes A/B/C/D, pesos tangente vs mercado, Sharpes, y los gráficos.
- Contrastar en texto: Sharpe tangente (con/sin short) vs Sharpe mercado VW, con el caveat del §9.
- Compilar a PDF. Nota: el `.tex` original usa `\usepackage[spanish]{babel}` comentado si tu
  distro no lo tiene; en una TeX Live completa reactívalo para acentos/guiones correctos.

---

## Dependencias

```
yfinance pandas numpy scipy scikit-learn cvxpy matplotlib
```
(+ acceso a BCCh para rf, o hardcode del último dato.)

## Orden de ejecución (`main.py`)

1. `universe` → nemos candidatos + tickers `.SN`
2. `prices` → diario + mensual, retornos simples
3. `liquidity` → recorte por dollar volume + staleness
4. filtro inclusión 36m → ventana común
5. `riskfree` → rf mensual
6. `estimation` → μ, Σ (+ shrinkage si aplica), A/B/C/D
7. `optimize` → frontera + tangente + QP no-short
8. `market` → portafolio VW
9. `plots` → figuras
10. `report` → PDF final
