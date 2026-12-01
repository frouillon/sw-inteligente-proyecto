"""Reentrena el modelo de clústeres de distritos del módulo 04 (KMeans, k = 3).

Parte del dataset ya preparado (data/district_clusters/dataset_distritos_clusteres.csv), que tiene
los 10 indicadores de carencia en % por distrito (Censo INEI 2017; ver "fuente" y "formula" de
cada variable en parametros_modelo.json) y la partición train / validacion / prueba.

Pasos (los mismos que usa la API para clasificar):
  1. Recortar cada indicador a [0, 100].
  2. StandardScaler ajustado con train + validacion (1 581 distritos).
  3. KMeans k=3, k-means++, n_init=20, random_state=42.
  4. Nombrar los clústeres por su índice de déficit (media de los z del centroide):
     el menor = prioridad Baja, el intermedio = Media, el mayor = Alta.
  5. Métricas internas en prueba (Silhouette, Davies-Bouldin, Calinski-Harabasz) y percentiles
     de la distancia al centroide (el p95 es el umbral de "atípico").
  6. Barrido de k = 2..8 (Silhouette e inercia) para justificar k = 3.

Por defecto NO modifica los artefactos: compara el resultado con parametros_modelo.json y
escribe el modelo reentrenado en --salida. Usa --sobrescribir para reemplazar los centroides,
el escalador, los percentiles y las métricas de parametros_modelo.json y las columnas cluster /
distancia_centroide / percentil_distancia / atipico del dataset.

Uso (desde backend/):
  python scripts/entrenar_clusters.py
  python scripts/entrenar_clusters.py --sobrescribir
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_ROOT / "data" / "district_clusters"
DATASET_PATH = DATA_DIR / "dataset_distritos_clusteres.csv"
PARAM_PATH = DATA_DIR / "parametros_modelo.json"

K = 3
SEED = 42
PRIORIDADES = ["Baja", "Media", "Alta"]  # por índice de déficit creciente


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--salida", type=Path, default=BACKEND_ROOT / "scripts" / "salida_clusters",
                        help="Carpeta donde se escribe parametros_reentrenados.json.")
    parser.add_argument("--sobrescribir", action="store_true",
                        help="Reemplaza el modelo en data/district_clusters/ (haz una copia antes).")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    params = json.loads(PARAM_PATH.read_text(encoding="utf-8"))
    variables = [v["nombre"] for v in params["variables"]]
    df = pd.read_csv(DATASET_PATH, dtype={"ubigeo": str}, encoding="utf-8")

    ajuste = df["conjunto"].isin(["train", "validacion"])
    prueba = df["conjunto"] == "prueba"
    usados = df["usado_modelo"].astype(bool)

    X = df[variables].clip(0, 100).to_numpy(dtype=float)
    scaler = StandardScaler().fit(X[ajuste])
    Z = scaler.transform(X)

    # --- barrido de k (justificación de k = 3) ---
    print("k  silhouette(ajuste)  inercia")
    for k in range(2, 9):
        km_k = KMeans(k, init="k-means++", n_init=20, random_state=SEED).fit(Z[ajuste])
        print(f"{k}  {silhouette_score(Z[ajuste], km_k.labels_):.4f}             {km_k.inertia_:.1f}")

    km = KMeans(K, init="k-means++", n_init=20, random_state=SEED).fit(Z[ajuste])

    # Etiquetas estables: 0 = menor déficit (Baja) ... 2 = mayor déficit (Alta).
    indice = km.cluster_centers_.mean(axis=1)
    orden = np.argsort(indice)
    centroides = km.cluster_centers_[orden]
    indice = indice[orden]

    dist_all = np.linalg.norm(Z[:, None, :] - centroides[None, :, :], axis=2)
    etiqueta = dist_all.argmin(axis=1)
    distancia = dist_all.min(axis=1)
    ref = distancia[ajuste]
    pct = {str(p): round(float(np.percentile(ref, p)), 6) for p in (50, 75, 90, 95, 99)}
    p95 = pct["95"]

    metricas_prueba = {
        "Silhouette": round(float(silhouette_score(Z[prueba], etiqueta[prueba])), 4),
        "Davies-Bouldin": round(float(davies_bouldin_score(Z[prueba], etiqueta[prueba])), 4),
        "Calinski-Harabasz": round(float(calinski_harabasz_score(Z[prueba], etiqueta[prueba])), 4),
    }

    # --- comparación con el modelo publicado ---
    previos = np.array(params["centroides_estandarizados"])
    orden_prev = np.argsort(previos.mean(axis=1))
    mapa_prev = {int(old): new for new, old in enumerate(orden_prev)}  # id publicado -> id por déficit
    previo_ordenado = df["cluster"].map(mapa_prev)
    acuerdo = float((previo_ordenado[usados] == etiqueta[usados]).mean())
    dif_centroides = float(np.abs(previos[orden_prev] - centroides).max())

    print("\nÍndice de déficit por clúster:", np.round(indice, 4).tolist())
    print("Métricas en prueba:", metricas_prueba, "| publicadas:", params["metricas"]["prueba"])
    print("Percentiles de distancia:", pct)
    print(f"Distritos con el mismo clúster que el modelo publicado: {acuerdo:.1%}")
    print(f"Diferencia máxima de centroides (z): {dif_centroides:.4f}")

    nuevo = {
        "preprocesamiento": {
            "tipo": "StandardScaler",
            "recorte": [0, 100],
            "media": scaler.mean_.tolist(),
            "desviacion": scaler.scale_.tolist(),
        },
        "centroides_estandarizados": centroides.tolist(),
        "indice_deficit": indice.tolist(),
        "prioridades": PRIORIDADES,
        "percentiles_distancia_entrenamiento": pct,
        "distancia_p95_entrenamiento": p95,
        "metricas_prueba": metricas_prueba,
    }
    args.salida.mkdir(parents=True, exist_ok=True)
    destino = args.salida / "parametros_reentrenados.json"
    destino.write_text(json.dumps(nuevo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nModelo reentrenado -> {destino}")

    if not args.sobrescribir:
        print("Artefactos publicados sin cambios (usa --sobrescribir para reemplazarlos).")
        return

    # Mantiene los ids publicados (0/1/2 con sus nombres) reasignando por el mismo orden de déficit.
    id_publicado = {new: int(old) for old, new in mapa_prev.items()}
    centroides_pub = np.empty_like(centroides)
    for new, old in id_publicado.items():
        centroides_pub[old] = centroides[new]
    params["preprocesamiento"]["media"] = scaler.mean_.tolist()
    params["preprocesamiento"]["desviacion"] = scaler.scale_.tolist()
    params["centroides_estandarizados"] = centroides_pub.tolist()
    params["regla_clasificacion"]["distancia_p95_entrenamiento"] = p95
    params["regla_clasificacion"]["percentiles_distancia_entrenamiento"] = pct
    params["metricas"]["prueba"] = metricas_prueba
    PARAM_PATH.write_text(json.dumps(params, ensure_ascii=False, indent=2), encoding="utf-8")

    df.loc[usados, "cluster"] = [id_publicado[int(e)] for e in etiqueta[usados]]
    df.loc[usados, "distancia_centroide"] = distancia[usados]
    df.loc[usados, "percentil_distancia"] = [float((ref <= d).mean()) for d in distancia[usados]]
    df.loc[usados, "atipico"] = distancia[usados] > p95
    nombres = {int(c): params["clusters"][str(c)]["nombre"] for c in range(K)}
    df.loc[usados, "nombre_cluster"] = df.loc[usados, "cluster"].astype(int).map(nombres)
    df.to_csv(DATASET_PATH, index=False, encoding="utf-8-sig")
    print(f"Sobrescritos {PARAM_PATH.name} y {DATASET_PATH.name}. Revisa perfiles_cluster.csv si cambió la asignación.")


if __name__ == "__main__":
    main()
