"""Construye las series anuales del módulo 02 a partir del Excel scrapeado del foro TripAdvisor Perú.

Uso (desde backend/):  python scripts/preparar_series_turismo.py ../datos/foro_tripadvisor_completo.xlsx
Replica el eje temporal del notebook de series temporales (ventanas anuales hacia atrás desde la
fecha de extracción). La limpieza es la básica del notebook de metodología técnica.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

N_MAX = 10
MIN_MENSAJES = 150
MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8,
         "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
REGIONES = ["Madre de Dios", "La Libertad", "San Martin", "Amazonas", "Ancash", "Apurimac", "Arequipa",
            "Ayacucho", "Cajamarca", "Callao", "Cusco", "Huancavelica", "Huanuco", "Ica", "Junin",
            "Lambayeque", "Lima", "Loreto", "Moquegua", "Pasco", "Piura", "Puno", "Tacna", "Tumbes", "Ucayali"]
SALIDA = Path(__file__).resolve().parents[1] / "data" / "tourism_forecast" / "series.json"


def parsear_fecha(f):
    if pd.isna(f):
        return np.nan, pd.NaT
    f = str(f).replace("\xa0", " ").strip().lower()
    m = re.match(r"hace (\d+) años?", f)
    if m:
        return int(m.group(1)), pd.NaT
    m = re.match(r"(\d{1,2}) de ([a-zñ]+)\.? de (\d{4})", f)
    if m and m.group(2)[:3] in MESES:
        return np.nan, pd.Timestamp(int(m.group(3)), MESES[m.group(2)[:3]], int(m.group(1)))
    return np.nan, pd.NaT


def region_desde_url(url):
    d = str(url).rsplit("/", 1)[-1].replace(".html", "")
    d = re.sub(r"^ShowTopic-g\d+-i\d+-k\d+-", "", d).replace("_", " ")
    if d.endswith("-Peru"):
        return "Perú (general)"
    mejor, pos = "Otras", -1
    for r in REGIONES:
        for m in re.finditer(rf"\b{r}\b", d):
            if m.start() > pos:
                mejor, pos = r, m.start()
    if mejor == "Otras" and re.search(r"Machu Picchu|Sacred Valley|Aguas Calientes", d):
        mejor = "Cusco"
    return mejor


def etiqueta(a):
    return f"{a - 1}/{str(a)[-2:]}"


def main(ruta):
    df = pd.read_excel(ruta)
    n_crudo = len(df)
    df["texto"] = df["texto"].fillna("").astype(str).str.strip()
    df = df.drop_duplicates(subset=["thread_id", "texto"])
    palabras = df["texto"].str.split().str.len()
    df = df[(palabras > 5) & (palabras <= 1000)].copy()

    parsed = df["fecha"].map(parsear_fecha)
    df["N"] = [p[0] for p in parsed]
    df["fecha_exacta"] = pd.to_datetime([p[1] for p in parsed])
    fe_min, fe_max = df["fecha_exacta"].min(), df["fecha_exacta"].max()
    f_ext = max(fe_max, fe_min + pd.DateOffset(years=1))
    anio_ext = f_ext.year
    ex = df["fecha_exacta"].notna()
    df.loc[ex, "N"] = ((f_ext - df.loc[ex, "fecha_exacta"]).dt.days // 365.25).astype(float)
    # originales: antigüedad de la respuesta más antigua del hilo
    df.loc[df["N"].isna(), "N"] = df.loc[df["N"].isna(), "thread_id"].map(df.groupby("thread_id")["N"].max())
    df = df[df["N"].notna()].copy()
    df["anio_cierre"] = anio_ext - df["N"].astype(int)
    df["region"] = df["url_tema"].map(region_desde_url)

    anios = list(range(anio_ext - N_MAX, anio_ext + 1))
    dv = df[df["anio_cierre"].isin(anios)]
    series = []

    def agregar(grupo, nombre, sub):
        s = sub.groupby("anio_cierre").size().reindex(anios, fill_value=0)
        if s.sum() >= MIN_MENSAJES:
            series.append({"grupo": grupo, "nombre": nombre, "valores": [int(v) for v in s.values]})

    agregar("Total", "Total del foro", dv)
    for r in dv["region"].value_counts().index:
        if r != "Otras":
            agregar("Región", r, dv[dv["region"] == r])
    agregar("Tipo de mensaje", "Consultas (originales)", dv[dv["tipo"] == "Original"])
    agregar("Tipo de mensaje", "Respuestas", dv[dv["tipo"] == "Respuesta"])

    out = {
        "fuente": "Foro TripAdvisor Perú (scraping propio)",
        "fecha_extraccion": str(f_ext.date()),
        "mensajes_crudos": int(n_crudo),
        "mensajes_limpios": int(len(df)),
        "mensajes_en_ventanas": int(len(dv)),
        "hilos": int(dv["thread_id"].nunique()),
        "anios_cierre": anios,
        "ventanas": [etiqueta(a) for a in anios],
        "covid": [2021],
        "series": series,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(series)} series guardadas en {SALIDA}")
    for s in series:
        print(f"  {s['grupo']:16s} {s['nombre']:28s} {s['valores']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../datos/foro_tripadvisor_completo.xlsx")
