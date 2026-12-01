"""Descarga y procesa los datos abiertos del OECE para el módulo 02 (portafolio de concursos).

Sin este paso el módulo funciona con la muestra de respaldo incluida
(data/tender_portfolio/muestra_respaldo.parquet, ~12 800 procesos). Este script descarga el corte
anual completo (~140 MB, formato OCDS) desde el Registro de Open Contracting, lo convierte a
parquet (data/tender_portfolio/oece_<año>_procesos.parquet) y regenera la muestra de respaldo.
Al reiniciar la API se usa el parquet completo.

Uso (desde backend/):  python scripts/preparar_datos_oece.py
"""

import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.modules.tender_portfolio.core import oece  # noqa: E402

t0 = time.time()
print("Descargando", oece.URL_BULK)
oece.descargar_bulk(lambda p: print(f"\r{p:.0%}", end=""))
print("\nProcesando JSON Lines (puede tardar unos minutos)...")
df = oece.procesar_bulk()
print(f"{len(df):,} procesos -> {oece.CACHE}  ({time.time() - t0:.0f} s)")

# Muestra de respaldo: vigentes + publicados en los últimos 60 días, para trabajar sin internet.
vig, fref, corte, retro = oece.concursos_vigentes(df)
recientes = df[df["fecha_publicacion"] >= fref - pd.Timedelta(days=60)]
muestra = df.loc[vig.index.union(recientes.index)]
muestra.to_parquet(oece.MUESTRA, index=False)
print(f"Vigentes: {len(vig)} (ref {fref.date()}, corte {corte.date()}, retroceso {retro} d)")
print(f"Muestra de respaldo: {len(muestra):,} procesos -> {oece.MUESTRA}")
