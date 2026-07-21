"""
Configuración central del proyecto de optimización de Markowitz (mercado chileno / IGPA).

Todas las convenciones "no negociables" del spec (sección 0) están fijadas aquí:
  - Retornos simples (no logarítmicos).
  - Frecuencia mensual para media/covarianza; diaria solo para liquidez.
  - Anualización solo para reportar.
  - Filtro de inclusión: >= 36 meses de historia válida.
  - Ventana de estimación: historial común más largo, con tope configurable.
  - rf: tasa nominal corta del gobierno (TPM como proxy), mensualizada con (1+r)^(1/12)-1.
"""

from __future__ import annotations
import os

# --------------------------------------------------------------------------------------
# Rutas
# --------------------------------------------------------------------------------------
PKG_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(PKG_DIR)
FIG_DIR = os.path.join(PROJECT_DIR, "figuras")
OUT_DIR = os.path.join(PROJECT_DIR, "outputs")
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

# --------------------------------------------------------------------------------------
# Ventanas de tiempo
# --------------------------------------------------------------------------------------
# Colchón de descarga: bajamos ~12 años de precios diarios para tener margen suficiente
# tanto para el filtro de liquidez (24m trailing) como para la ventana de estimación.
DOWNLOAD_YEARS = 12

# Filtro de inclusión: mínimo de meses con dato válido para que un activo sea candidato.
MIN_MONTHS_HISTORY = 36

# Ventana de estimación: tope de años a usar en la estimación de mu/Sigma (mensual).
# Se usa el historial común más largo de los sobrevivientes, recortado a este tope.
MAX_ESTIMATION_YEARS = 10

# Ventana trailing (en meses) para el filtro de liquidez, sobre datos diarios.
LIQUIDITY_TRAILING_MONTHS = 24

# --------------------------------------------------------------------------------------
# Umbrales de liquidez (sección 4 del spec)
# --------------------------------------------------------------------------------------
# 1) Dollar volume medio diario: se bota el decil inferior.
DOLLAR_VOLUME_DROP_QUANTILE = 0.10
# 2) Fracción máxima de días con retorno cero (staleness proxy). Sobre esto, se bota.
MAX_ZERO_RETURN_FRACTION = 0.30

# --------------------------------------------------------------------------------------
# Risk-free (sección 5 del spec)
# --------------------------------------------------------------------------------------
# TPM (Tasa de Política Monetaria) nominal anual de Chile.
#
# FUENTE: Banco Central de Chile, Base de Datos Estadísticos (BDE), indicadores diarios,
#         serie TPM. Página consultada:
#         https://si3.bcentral.cl/indicadoressiete/secure/Serie.aspx?gcode=TPM
# VALOR:  4.50% anual.
# FECHA DE OBTENCIÓN: 2026-07-18. La serie muestra la TPM mantenida en 4.50% durante
#         todo 2026 (vigente desde la reunión de política monetaria de fines de 2025).
#
# No se dispone de credenciales de la API BDE del BCCh, por lo que el valor se obtuvo por
# consulta pública a la página de indicadores del Banco Central y se hardcodea aquí.
# Es un dato real reciente, no un placeholder.
RF_ANNUAL = 0.045  # 4.50% anual (TPM, BCCh, 2026-07-18)
RF_SOURCE = "TPM BCCh (indicadores diarios BDE), 4.50% anual, consultado 2026-07-18"

# Intentar mensualizar dinámicamente en riskfree.py; este es el fallback documentado.
# Mensualización correcta: (1+r)^(1/12) - 1 (NO r/12).

# --------------------------------------------------------------------------------------
# Estimación (sección 6 del spec)
# --------------------------------------------------------------------------------------
# Ledoit-Wolf shrinkage. Si use_shrinkage="auto", se activa automáticamente cuando
# cond(Sigma) > SHRINKAGE_COND_THRESHOLD o cuando T no es holgado vs N.
# Alternativas: True (forzar), False (nunca).
USE_SHRINKAGE = "auto"
SHRINKAGE_COND_THRESHOLD = 1e4
# T "holgado" vs N: exigimos al menos este múltiplo T/N para no gatillar shrinkage por dimensión.
SHRINKAGE_TN_RATIO = 2.0

# --------------------------------------------------------------------------------------
# Optimización / frontera
# --------------------------------------------------------------------------------------
# Número de puntos en la grilla de mu_p para trazar las fronteras.
FRONTIER_POINTS = 120
# La grilla de mu objetivo se extiende como múltiplo del rango de mu individuales.
FRONTIER_MU_PAD = 0.20

# --------------------------------------------------------------------------------------
# Modo out-of-sample (sección 9 del spec)
# --------------------------------------------------------------------------------------
# "simple": todo in-sample (default, decidido con el usuario). Se incluye caveat en el reporte.
# "split":  no implementado/activado en esta corrida (dejado como flag para el futuro).
OUT_OF_SAMPLE = "simple"
SPLIT_FRACTION = 0.70  # solo relevante si OUT_OF_SAMPLE == "split" (no usado en esta corrida)

# --------------------------------------------------------------------------------------
# Descarga yfinance
# --------------------------------------------------------------------------------------
YF_SUFFIX = ".SN"           # sufijo Bolsa de Santiago en Yahoo Finance
YF_RETRY = 3                # reintentos por ticker ante fallo/429
YF_DELAY = 1.0              # delay base (segundos) entre reintentos / descargas
