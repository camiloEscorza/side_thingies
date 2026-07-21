"""
Construcción del universo accionario chileno (proxy IGPA amplio).

Decisión (spec §2, y confirmada con el usuario): usamos el fallback pragmático de una lista
curada de ~60-80 nemos chilenos líquidos conocidos (bancos, retail, commodities, utilities,
forestales, salmoneras, inmobiliarias, etc.) y dejamos que el filtro de liquidez (§4) haga el
recorte real. NO se scrapea la Bolsa de Santiago para la composición exacta del IGPA.

Cada nemo se mapea a su ticker de Yahoo Finance con sufijo `.SN`. Algunos nemos no calzan 1:1
(series B con guion, cambios de razón social, fusiones/deslistados); los que fallen la descarga
se loggean en prices.py y quedan fuera automáticamente.

Snapshot de la lista: 2026-07-18.
"""

from __future__ import annotations
from ..config import YF_SUFFIX

# Nemo (Bolsa de Santiago) -> ticker Yahoo Finance (sin sufijo; se agrega .SN).
# Mantenemos el mapeo explícito porque varias series usan guiones o razones sociales distintas.
_RAW = {
    # --- Bancos / financieras ---
    "BANCO DE CHILE": "CHILE",
    "BSANTANDER": "BSANTANDER",
    "BCI": "BCI",
    "ITAUCL": "ITAUCL",              # Itaú Chile (ex Itaú Corpbanca)
    "BICECORP": "BICECORP",
    "SECURITY": "SECURITY",          # Grupo Security
    "ILC": "ILC",                    # Inversiones La Construcción
    "CONSORCIO": "CONSORCIO",        # Consorcio Financiero
    "BOLSA": "BOLSA",                # Bolsa de Comercio de Santiago
    # --- Commodities / minería / químicos ---
    "SQM-B": "SQM-B",                # Soquimich serie B
    "CAP": "CAP",
    "PUCOBRE": "PUCOBRE",
    "ENAEX": "ENAEX",
    "MOLYMET": "MOLYMET",
    # --- Forestales / celulosa ---
    "CMPC": "CMPC",
    "COPEC": "COPEC",                # Empresas Copec (energía+forestal)
    "MASISA": "MASISA",
    # --- Retail / consumo ---
    "FALABELLA": "FALABELLA",
    "CENCOSUD": "CENCOSUD",
    "RIPLEY": "RIPLEY",
    "FORUS": "FORUS",
    "HITES": "HITES",
    "TRICOT": "TRICOT",
    "SMU": "SMU",
    "SMU (UNIMARC)": "SMU",
    "CENCOSHOPP": "CENCOSHOPP",      # Cencosud Shopping
    "MALLPLAZA": "MALLPLAZA",
    "PARAUCO": "PARAUCO",            # Parque Arauco
    # --- Bebidas / alimentos ---
    "CCU": "CCU",
    "ANDINA-B": "ANDINA-B",          # Embotelladora Andina serie B
    "CONCHATORO": "CONCHATORO",
    "EMBONOR-B": "EMBONOR-B",
    "WATTS": "WATTS",
    "IANSA": "IANSA",
    # --- Salmoneras / pesca ---
    "MULTIX": "MULTIX",              # Multi X (ex Multiexport Foods)
    "BLUMAR": "BLUMAR",
    "CAMANCHACA": "CAMANCHACA",
    "AUSTRALIS": "AUSTRALIS",
    # --- Utilities / energía ---
    "ENELCHILE": "ENELCHILE",
    "ENELAM": "ENELAM",              # Enel Américas
    "ENELGXCH": "ENELGXCH",          # Enel Generación Chile
    "COLBUN": "COLBUN",
    "AESANDES": "AESANDES",          # AES Andes (ex AES Gener)
    "ECL": "ECL",                    # Engie Energía Chile
    "GASCO": "GASCO",
    "LIPIGAS": "LIPIGAS",
    "AGUAS-A": "AGUAS-A",            # Aguas Andinas serie A
    "IAM": "IAM",                    # Inversiones Aguas Metropolitanas
    # --- Telecom / TI ---
    "ENTEL": "ENTEL",
    "SONDA": "SONDA",
    # --- Transporte / logística ---
    "VAPORES": "VAPORES",            # Cía Sud Americana de Vapores
    "SMSAAM": "SMSAAM",              # SM SAAM
    "LTM": "LTM",                    # LATAM Airlines
    # --- Construcción / inmobiliario / ingeniería ---
    "SALFACORP": "SALFACORP",
    "BESALCO": "BESALCO",
    "PAZ": "PAZ",                    # Paz Corp
    "SOCOVESA": "SOCOVESA",
    "MOLLERPEREZ": "MOLLER",         # Moller y Pérez-Cotapos
    "ECHEVERRIA": "ECHEVERRIA",      # Echeverría Izquierdo
    # --- Holdings / conglomerados ---
    "QUINENCO": "QUINENCO",
    "ANTARCHILE": "ANTARCHILE",
    "ORO BLANCO": "ORO_BLANCO",
    "NORTEGRAN": "NORTEGRAN",
    "INVERCAP": "INVERCAP",
    "SK": "SK",                      # Sigdo Koppers
    "INVEXANS": "INVEXANS",
    "NUEVAPOLAR": "NUEVAPOLAR",      # Empresas La Polar
    "MINERA": "MINERA",              # Minera Valparaíso
    "ZOFRI": "ZOFRI",
    # --- Salud ---
    "BANMEDICA": "BANMEDICA",
    "INDISA": "INDISA",
    "CLINICALCONDES": "CLINICALCONDES",  # Clínica Las Condes
    # --- Industria / manufactura ---
    "CINTAC": "CINTAC",
    "SOQUICOM": "SOQUICOM",
    "MELON": "MELON",
    "MULTIFOODS": "MULTIFOODS",
}


def build_universe() -> dict[str, str]:
    """
    Devuelve un dict {nemo: ticker_yf} deduplicado por ticker de Yahoo Finance.
    El ticker incluye el sufijo .SN.
    """
    seen: set[str] = set()
    universe: dict[str, str] = {}
    for nemo, base in _RAW.items():
        yf = f"{base}{YF_SUFFIX}"
        if yf in seen:
            continue
        seen.add(yf)
        universe[nemo] = yf
    return universe


if __name__ == "__main__":
    u = build_universe()
    print(f"Universo candidato: {len(u)} tickers únicos")
    for nemo, yf in u.items():
        print(f"  {nemo:22s} -> {yf}")
