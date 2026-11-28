"""Datos, perfiles y clasificación de clústeres de distritos del Perú."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# service.py -> district_clusters -> modules -> app -> backend
BACKEND_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = BACKEND_ROOT / "data" / "district_clusters"
DATASET_PATH = DATA_DIR / "dataset_distritos_clusteres.csv"
PERFIL_PATH = DATA_DIR / "perfiles_cluster.csv"
PARAM_PATH = DATA_DIR / "parametros_modelo.json"
GEO_PATH = DATA_DIR / "geo" / "distritos_peru_plotly.geojson"

VARIABLES = [
    "sin_agua_red",
    "agua_irregular",
    "sin_alcantarillado",
    "sin_alumbrado",
    "cocina_contaminante",
    "sin_internet",
    "sin_celular",
    "piso_tierra",
    "paredes_no_nobles",
    "techo_precario",
]

VARIABLES_UI: dict[str, dict[str, str]] = {
    "sin_agua_red": {
        "label": "Sin agua por red",
        "categoria": "Agua",
        "help": "Porcentaje de viviendas sin agua por red pública domiciliaria.",
    },
    "agua_irregular": {
        "label": "Agua no diaria",
        "categoria": "Agua",
        "help": "Porcentaje de hogares con red que no reciben agua todos los días, sobre el total de hogares.",
    },
    "sin_alcantarillado": {
        "label": "Sin alcantarillado",
        "categoria": "Saneamiento",
        "help": "Porcentaje de viviendas sin alcantarillado por red pública.",
    },
    "sin_alumbrado": {
        "label": "Sin alumbrado",
        "categoria": "Energía",
        "help": "Porcentaje de viviendas sin alumbrado eléctrico.",
    },
    "cocina_contaminante": {
        "label": "Cocina contaminante",
        "categoria": "Cocina",
        "help": "Porcentaje de hogares que cocinan con leña, carbón, bosta u otro combustible contaminante.",
    },
    "sin_internet": {
        "label": "Sin internet",
        "categoria": "Conectividad",
        "help": "Porcentaje de hogares sin internet.",
    },
    "sin_celular": {
        "label": "Sin celular",
        "categoria": "Conectividad",
        "help": "Porcentaje de hogares sin teléfono celular.",
    },
    "piso_tierra": {
        "label": "Piso de tierra",
        "categoria": "Vivienda",
        "help": "Porcentaje de viviendas con piso de tierra.",
    },
    "paredes_no_nobles": {
        "label": "Paredes no nobles",
        "categoria": "Vivienda",
        "help": "Porcentaje de viviendas con paredes de adobe, material precario, madera o no especificado.",
    },
    "techo_precario": {
        "label": "Techo precario",
        "categoria": "Vivienda",
        "help": "Porcentaje de viviendas con techo de caña, estera, paja, triplay u otro material precario; no incluye calamina.",
    },
}

CATEGORIAS = ["Agua", "Saneamiento", "Energía", "Cocina", "Conectividad", "Vivienda"]
PRIORIDAD_COLORS = {"Alta": "#f87171", "Media": "#f59e0b", "Baja": "#10b981"}
CLUSTER_COLORS = {0: "#10b981", 1: "#f59e0b", 2: "#f87171"}
CLUSTER_ORDER = [2, 1, 0]
CLUSTER_DISPLAY = {
    "C0 - Agua + Vivienda (Baja)": "C0 - Agua + Vivienda (Baja)",
    "C1 - Vivienda + Conectividad (Media)": "C1 - Vivienda + Conectividad (Media)",
    "C2 - Agua + Energia (Alta)": "C2 - Agua + Energía (Alta)",
}
CLUSTER_DESCRIPTIONS = {
    0: (
        "Distritos con mejor cobertura relativa de servicios y vivienda; concentran la mayor "
        "parte de las viviendas. Persisten brechas de continuidad del agua e internet. "
        "Prioridad baja, orientada al cierre de brechas específicas."
    ),
    1: (
        "Distritos con vivienda y conectividad deficitarias: piso de tierra, paredes no nobles "
        "y ausencia de internet; el acceso a agua y alcantarillado es intermedio. Prioridad "
        "media para mejoramiento de vivienda y conectividad."
    ),
    2: (
        "Distritos con las mayores carencias en agua por red, alcantarillado, alumbrado y cocina; "
        "predominan los combustibles contaminantes y los materiales precarios. Prioridad alta "
        "para infraestructura básica."
    ),
}


def nombre_cluster_ui(nombre: str) -> str:
    """Devuelve el nombre del cluster con tildes para la interfaz."""
    return CLUSTER_DISPLAY.get(nombre, nombre.replace("Energia", "Energía"))


def _json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        number = float(value)
        return None if not math.isfinite(number) else number
    if isinstance(value, float):
        return None if not math.isfinite(value) else value
    return value


@lru_cache(maxsize=1)
def _load_core() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any], np.ndarray, pd.Series]:
    """Carga dataset, perfiles, parámetros y distancias de referencia (una sola vez)."""
    df = pd.read_csv(DATASET_PATH, dtype={"ubigeo": str}, encoding="utf-8")
    perfiles = pd.read_csv(PERFIL_PATH, encoding="utf-8").set_index("cluster")
    parametros = json.loads(PARAM_PATH.read_text(encoding="utf-8"))

    faltantes = [variable for variable in VARIABLES if variable not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan variables en el dataset: {faltantes}")
    if df[VARIABLES].isna().any().any():
        raise ValueError("El dataset contiene valores nulos en las variables del modelo.")

    df["nombre_cluster_ui"] = df["nombre_cluster"].map(nombre_cluster_ui)
    df["indice"] = df["indice_deficit_cluster"]

    mascara = df["conjunto"].isin(["train", "validacion"])
    distancias = df.loc[mascara, "distancia_centroide"].to_numpy(dtype=float)
    if len(distancias) != 1581:
        raise ValueError(f"Se esperaban 1 581 distancias de referencia; hay {len(distancias)}.")

    nacional = df[VARIABLES].mean()
    return df, perfiles, parametros, distancias, nacional


@lru_cache(maxsize=1)
def _load_geo() -> dict[str, Any]:
    """Carga la cartografía preparada para Plotly/d3."""
    return json.loads(GEO_PATH.read_text(encoding="utf-8"))


def _resumen_cluster(df: pd.DataFrame, cluster: int) -> dict[str, float | int]:
    sub = df[df["cluster"] == cluster]
    viviendas = float(sub["total_viviendas"].sum())
    total_viviendas = float(df["total_viviendas"].sum())
    return {
        "distritos": int(len(sub)),
        "pct_distritos": 100.0 * len(sub) / len(df),
        "viviendas": int(viviendas),
        "pct_viviendas": 100.0 * viviendas / total_viviendas,
    }


def _texto_resultado(
    nombre_ui: str,
    prioridad: str,
    carencias: list[str],
    comparacion: list[dict[str, float | str]],
) -> str:
    """Redacta una lectura breve del resultado y de las brechas frente al cluster."""
    partes = [
        f"El distrito se clasifica en **{nombre_ui}**, prioridad **{prioridad}**.",
        f"Las carencias principales de este grupo son: {', '.join(carencias[:3])}.",
    ]
    altas = sorted(
        (fila for fila in comparacion if float(fila["brecha_cluster"]) >= 5),
        key=lambda fila: float(fila["brecha_cluster"]),
        reverse=True,
    )[:3]
    bajas = sorted(
        (fila for fila in comparacion if float(fila["brecha_cluster"]) <= -5),
        key=lambda fila: float(fila["brecha_cluster"]),
    )[:3]

    if altas:
        detalle = ", ".join(
            f"{fila['etiqueta']} (+{float(fila['brecha_cluster']):.1f} pp)" for fila in altas
        )
        partes.append(
            f"Frente al promedio del grupo, el distrito presenta mayores carencias en {detalle}."
        )
    else:
        partes.append("El perfil está cerca del promedio del grupo en las variables evaluadas.")

    if bajas:
        detalle = ", ".join(
            f"{fila['etiqueta']} ({float(fila['brecha_cluster']):.1f} pp)" for fila in bajas
        )
        partes.append(f"Presenta menores carencias relativas en {detalle}.")

    return " ".join(partes)


class DistrictClustersService:
    """Servicio del módulo: expone estado, cartografía, distritos y clasificación."""

    def status(self) -> dict[str, Any]:
        df, perfiles, parametros, _distancias, nacional = _load_core()
        clusters = []
        for cluster in CLUSTER_ORDER:
            fila = perfiles.loc[cluster]
            resumen = _resumen_cluster(df, cluster)
            nombre = str(fila["nombre_cluster"])
            prioridad = str(fila["prioridad"])
            clusters.append(
                {
                    "id": cluster,
                    "nombre": nombre,
                    "nombre_ui": nombre_cluster_ui(nombre),
                    "prioridad": prioridad,
                    "color": PRIORIDAD_COLORS.get(prioridad, "#9aa3b2"),
                    "indice": round(float(fila["indice_deficit"]), 4),
                    "descripcion": CLUSTER_DESCRIPTIONS[cluster],
                    "carencias_principales": [
                        item.strip() for item in str(fila["top_deficits"]).split(",")
                    ],
                    "distritos": resumen["distritos"],
                    "pct_distritos": round(resumen["pct_distritos"], 2),
                    "viviendas": resumen["viviendas"],
                    "pct_viviendas": round(resumen["pct_viviendas"], 2),
                    "perfil": {variable: round(float(fila[variable]), 2) for variable in VARIABLES},
                }
            )
        algoritmo = parametros.get("algoritmo", "")
        if isinstance(algoritmo, dict):
            algoritmo = algoritmo.get("tipo", "K-Means")
        return {
            "module": "district-clusters",
            "dataset": {
                "rows": int(len(df)),
                "ubigeos": int(df["ubigeo"].nunique()),
                "departamentos": int(df["departamento"].nunique()),
                "provincias": int(df["provincia"].nunique()),
                "viviendas": int(df["total_viviendas"].sum()),
                "source": "INEI — Censos Nacionales 2017",
            },
            "model": {
                "algoritmo": str(algoritmo),
                "version": str(parametros.get("version_modelo", "")),
                "n_clusters": int(len(parametros.get("clusters", {}))),
                "variables": len(VARIABLES),
                "p95": round(
                    float(parametros["regla_clasificacion"]["distancia_p95_entrenamiento"]), 6
                ),
                "metricas": _json_safe(parametros.get("metricas", {})),
            },
            "variables": [
                {
                    "key": variable,
                    "label": VARIABLES_UI[variable]["label"],
                    "categoria": VARIABLES_UI[variable]["categoria"],
                    "help": VARIABLES_UI[variable]["help"],
                }
                for variable in VARIABLES
            ],
            "clusters": clusters,
            "promedio_nacional": {
                variable: round(float(nacional[variable]), 2) for variable in VARIABLES
            },
        }

    def districts(self) -> list[dict[str, Any]]:
        """Filas compactas para filtros, tabla y mapa (sin geometría)."""
        df, _perfiles, _parametros, _distancias, _nacional = _load_core()
        columnas = [
            "ubigeo",
            "departamento",
            "provincia",
            "distrito",
            "cluster",
            "nombre_cluster_ui",
            "prioridad",
            "indice",
            *VARIABLES,
        ]
        filas: list[dict[str, Any]] = []
        for registro in df[columnas].to_dict(orient="records"):
            fila: dict[str, Any] = {
                "ubigeo": str(registro["ubigeo"]),
                "departamento": str(registro["departamento"]),
                "provincia": str(registro["provincia"]),
                "distrito": str(registro["distrito"]),
                "cluster": int(registro["cluster"]),
                "nombre_cluster_ui": str(registro["nombre_cluster_ui"]),
                "prioridad": str(registro["prioridad"]),
                "indice": round(float(registro["indice"]), 4),
            }
            for variable in VARIABLES:
                fila[variable] = round(float(registro[variable]), 2)
            filas.append(fila)
        return filas

    def geojson(self) -> dict[str, Any]:
        """GeoJSON ligero: conserva la geometría y solo el ubigeo en propiedades."""
        geo = _load_geo()
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ubigeo": str(feature["properties"]["ubigeo"])},
                    "geometry": feature["geometry"],
                }
                for feature in geo["features"]
            ],
        }

    def predict(self, valores: dict[str, float]) -> dict[str, Any]:
        """Clasifica un distrito nuevo con medias, desviaciones y centroides del JSON."""
        _df, perfiles, parametros, referencia, nacional = _load_core()
        x = np.array([float(valores[variable]) for variable in VARIABLES], dtype=float)
        x = np.clip(x, 0.0, 100.0)

        media = np.asarray(parametros["preprocesamiento"]["media"], dtype=float)
        desviacion = np.asarray(parametros["preprocesamiento"]["desviacion"], dtype=float)
        centroides = np.asarray(parametros["centroides_estandarizados"], dtype=float)
        z = (x - media) / desviacion
        distancias = np.linalg.norm(centroides - z, axis=1)

        cluster = int(np.argmin(distancias))
        distancia = float(distancias[cluster])
        p95 = float(parametros["regla_clasificacion"]["distancia_p95_entrenamiento"])
        percentil = float(
            np.searchsorted(np.sort(referencia), distancia, side="right")
            / len(referencia)
            * 100
        )
        info = parametros["clusters"][str(cluster)]
        perfil = perfiles.loc[cluster, VARIABLES].astype(float)

        comparacion: list[dict[str, float | str]] = []
        for variable in VARIABLES:
            valor = float(valores[variable])
            medio = float(perfil[variable])
            nacional_var = float(nacional[variable])
            comparacion.append(
                {
                    "variable": variable,
                    "etiqueta": VARIABLES_UI[variable]["label"],
                    "distrito": round(valor, 2),
                    "cluster": round(medio, 2),
                    "nacional": round(nacional_var, 2),
                    "brecha_cluster": round(valor - medio, 2),
                }
            )

        nombre_ui = nombre_cluster_ui(str(info["nombre"]))
        prioridad = str(info["prioridad"])
        carencias = [str(item) for item in info["carencias_principales"]]
        return {
            "cluster": cluster,
            "nombre_cluster": str(info["nombre"]),
            "nombre_cluster_ui": nombre_ui,
            "prioridad": prioridad,
            "color": PRIORIDAD_COLORS.get(prioridad, "#9aa3b2"),
            "indice": round(float(info["indice_deficit"]), 4),
            "descripcion": CLUSTER_DESCRIPTIONS.get(cluster, ""),
            "top_deficits": carencias,
            "distancia": round(distancia, 4),
            "percentil": round(percentil, 2),
            "atipico": distancia > p95,
            "p95": round(p95, 6),
            "comparacion": comparacion,
            "lectura": _texto_resultado(nombre_ui, prioridad, carencias, comparacion),
        }


district_clusters_service = DistrictClustersService()
