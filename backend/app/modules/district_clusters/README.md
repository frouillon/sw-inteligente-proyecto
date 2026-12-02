# 04 · Clústeres de distritos del Perú (KMeans)

> Guía para exponer el módulo en unos 5 minutos. Elige las partes que quieras contar; el orden sugerido está al final.

![Módulo 04](../../../../docs/img/04_mapa.jpg)

## 1. El problema (30 s)

El Estado tiene que decidir **dónde invertir primero** en agua, desagüe, electricidad y conectividad. El módulo agrupa los **1 874 distritos** del Perú según sus carencias de vivienda y servicios y los pinta en un mapa con su prioridad.

## 2. Las variables (30 s)

Porcentaje de hogares del distrito **sin** agua por red, con agua irregular, sin alcantarillado, sin alumbrado, con cocina contaminante, sin internet, sin celular y con piso de tierra, entre otras. Son datos censales y valen de 0 a 100.

## 3. El modelo (1 min 30 s)

1. **Estandarizar** con `StandardScaler`, para que ninguna variable domine por su escala.
2. **KMeans con k = 3**, k-means++ y 20 inicializaciones.
3. Se eligió k = 3 comparando silhouette e inercia para varios k.

```python
# backend/scripts/entrenar_clusters.py
scaler = StandardScaler().fit(X[ajuste])
km = KMeans(K, init="k-means++", n_init=20, random_state=SEED).fit(Z[ajuste])
```

**Clasificar un distrito nuevo** no requiere scikit-learn en la API: se estandariza con la media y la desviación guardadas en JSON y se busca el centroide más cercano.

```python
# service.py · predict
z = (x - media) / desviacion
distancias = np.linalg.norm(centroides - z, axis=1)
cluster = int(np.argmin(distancias))
...
"atipico": distancia > p95,   # más lejos que el 95 % de los distritos de entrenamiento
```

## 4. Resultado (45 s)

| Clúster | Perfil | Prioridad |
|---|---|---|
| C0 | Agua + Vivienda | Baja |
| C1 | Vivienda + Conectividad | Media |
| C2 | Agua + Energía | **Alta** |

Métricas en el conjunto de prueba: **silhouette 0.315**, Davies-Bouldin 1.20. Con validación cruzada el ARI es 0.90, o sea que los grupos son estables.

## 5. Demo (1 min)

1. Mostrar el mapa coloreado por prioridad y pasar el cursor por algunos distritos.
2. En *Evaluar*, cargar valores de un distrito rural y ver a qué clúster cae y cómo se compara con la media nacional.
3. Poner valores extremos para que salga el aviso de **atípico**.

![Evaluar](../../../../docs/img/04_evaluar.jpg)

## 6. Limitaciones

- Silhouette de 0.3: los grupos se solapan, porque la pobreza es un continuo y no tres cajas.
- Depende de datos censales, que no se actualizan cada año.

## Archivos

| Capa | Archivo |
|---|---|
| Entrenamiento | `backend/scripts/entrenar_clusters.py` |
| Clasificación y perfiles | `backend/app/modules/district_clusters/service.py` |
| Datos | `backend/data/district_clusters/` (dataset, perfiles, parámetros, GeoJSON) |
| Pantalla y mapa | `frontend/src/modules/district-clusters/index.tsx` (d3-geo) |

## Guion sugerido de 5 min

| Tiempo | Qué decir |
|---|---|
| 0:00 a 0:30 | Problema |
| 0:30 a 1:00 | Variables |
| 1:00 a 2:30 | Estandarizar + KMeans + centroide más cercano |
| 2:30 a 3:15 | Los 3 clústeres y sus métricas |
| 3:15 a 4:30 | Demo con el mapa y la evaluación |
| 4:30 a 5:00 | Limitaciones y cierre |
