"""
Tasa libre de riesgo (spec §5).

Fuente: TPM (Tasa de Política Monetaria) nominal de Chile, proxy limpio del instrumento nominal
corto del gobierno. Nominal (correcto: los retornos accionarios están en pesos nominales).

No hay credenciales para la API BDE del BCCh; el valor anual se obtuvo por consulta pública a la
página de indicadores del Banco Central (ver config.RF_SOURCE) y se hardcodea en config.RF_ANNUAL.

Mensualización: rf_m = (1 + rf_anual)^(1/12) - 1  (NO rf_anual/12).
"""

from __future__ import annotations
from ..config import RF_ANNUAL, RF_SOURCE


def get_riskfree() -> dict:
    """Devuelve dict con rf anual, rf mensual y metadatos de fuente."""
    rf_annual = RF_ANNUAL
    rf_monthly = (1.0 + rf_annual) ** (1.0 / 12.0) - 1.0
    return {
        "rf_annual": rf_annual,
        "rf_monthly": rf_monthly,
        "source": RF_SOURCE,
    }
