"""
Descarga de precios (yfinance) y derivación de series mensuales.

Convenciones (spec §3):
  - Usar Adj Close (total return: incorpora dividendos y splits). NO usar Close para retornos.
  - Bajar diario (para el filtro de liquidez) y derivar mensual (último día hábil del mes).
  - Retornos mensuales SIMPLES: prices.pct_change().
  - NO forzar dropna global agresivo antes del filtro de inclusión (§4/§0): eso botaría activos
    válidos con historia parcial al inicio. Aquí solo descargamos y organizamos; el recorte a la
    ventana común se hace después de aplicar el filtro de 36 meses.

Se cachean las descargas en outputs/price_cache/ para que las re-corridas no re-descarguen
(y para no gatillar rate-limits 429 de yfinance innecesariamente).
"""

from __future__ import annotations
import os
import time
import warnings

import pandas as pd

from ..config import DOWNLOAD_YEARS, OUT_DIR, YF_RETRY, YF_DELAY

warnings.simplefilter("ignore", FutureWarning)

_CACHE_DIR = os.path.join(OUT_DIR, "price_cache")
os.makedirs(_CACHE_DIR, exist_ok=True)


def _download_one(ticker: str, start: str) -> pd.DataFrame | None:
    """Descarga diaria de un ticker con reintentos ante fallo / rate-limit."""
    import yfinance as yf

    for attempt in range(1, YF_RETRY + 1):
        try:
            df = yf.download(
                ticker,
                start=start,
                interval="1d",
                auto_adjust=False,   # necesitamos 'Adj Close' explícito + 'Close'/'Volume' crudos
                progress=False,
                threads=False,
            )
            if df is not None and not df.empty:
                # yfinance puede devolver columnas MultiIndex incluso para 1 ticker.
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                return df
        except Exception as exc:  # noqa: BLE001
            print(f"    [warn] {ticker}: intento {attempt}/{YF_RETRY} falló ({exc})")
        time.sleep(YF_DELAY * attempt)  # backoff creciente
    return None


def download_prices(universe: dict[str, str], use_cache: bool = True) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """
    Descarga (o carga de caché) los precios diarios de todos los tickers del universo.

    Devuelve:
      data:   {ticker_yf: DataFrame diario con columnas Close, Adj Close, Volume, ...}
      failed: lista de tickers que no devolvieron datos.
    """
    start = (pd.Timestamp.today() - pd.DateOffset(years=DOWNLOAD_YEARS)).strftime("%Y-%m-%d")
    data: dict[str, pd.DataFrame] = {}
    failed: list[str] = []

    for i, (nemo, ticker) in enumerate(universe.items(), 1):
        # Cache en pickle (no requiere pyarrow); re-corridas no re-descargan.
        cache_path = os.path.join(_CACHE_DIR, f"{ticker}.pkl")
        df = None
        if use_cache and os.path.exists(cache_path):
            try:
                df = pd.read_pickle(cache_path)
            except Exception:  # noqa: BLE001
                df = None

        if df is None:
            print(f"  [{i:2d}/{len(universe)}] descargando {ticker} ({nemo})")
            df = _download_one(ticker, start)
            if df is not None:
                try:
                    df.to_pickle(cache_path)
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(YF_DELAY * 0.5)  # pequeño delay entre tickers para evitar 429

        if df is None or df.empty or "Adj Close" not in df.columns:
            print(f"    [fail] {ticker} ({nemo}): sin datos utilizables")
            failed.append(ticker)
            continue

        data[ticker] = df

    return data, failed


def monthly_adj_close(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Panel mensual de Adj Close: último día hábil del mes por ticker.
    Columnas = tickers, index = fin de mes. NO se hace dropna global aquí (historia parcial OK).
    """
    cols = {}
    for ticker, df in data.items():
        s = df["Adj Close"].copy()
        s.index = pd.to_datetime(s.index)
        cols[ticker] = s.resample("ME").last()
    panel = pd.DataFrame(cols).sort_index()
    return panel


def monthly_returns(monthly_prices: pd.DataFrame) -> pd.DataFrame:
    """
    Retornos mensuales SIMPLES por ticker. Sin dropna global: cada columna arranca cuando
    tiene su primer par de precios válidos consecutivos.
    """
    return monthly_prices.pct_change(fill_method=None)


def daily_close_volume(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Paneles diarios de Close (crudo, NO ajustado) y Volume, para el filtro de liquidez.
    El dollar-volume se calcula con Close crudo * Volume (montos transados reales).
    """
    close = {}
    volume = {}
    for ticker, df in data.items():
        idx = pd.to_datetime(df.index)
        close[ticker] = pd.Series(df["Close"].values, index=idx)
        volume[ticker] = pd.Series(df["Volume"].values, index=idx)
    return pd.DataFrame(close).sort_index(), pd.DataFrame(volume).sort_index()
