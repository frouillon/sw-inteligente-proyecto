# 01 · Tasación Lima (Random Forest)

> Guía para exponer el módulo en unos 5 minutos. Elige las partes que quieras contar; el orden sugerido está al final.

![Módulo 01](../../../../docs/img/01_tasacion.jpg)

## 1. El problema (30 s)

Comprar o vender un inmueble en Lima sin una referencia de precio es arriesgado. El módulo **estima el precio de venta** de un departamento, casa o dúplex en 20 distritos a partir de sus características.

## 2. Entradas y salida (30 s)

- **Entradas:** distrito, tipo de inmueble, área (m²), dormitorios, baños, cocheras y antigüedad.
- **Salida:** precio en USD y PEN, precio por m², comparación con la mediana del distrito y un rango de ± MAE.

## 3. El modelo (1 min 30 s)

Un `Pipeline` de scikit-learn: one-hot para las categorías, mediana para los números faltantes y un **Random Forest**.

```python
# service.py · build_pipeline
preprocessor = ColumnTransformer(transformers=[
    ("cat", make_one_hot(), CATEGORICAL_FEATURES),                     # distrito, tipo
    ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), NUMERIC_FEATURES),
])
regressor = RandomForestRegressor(n_estimators=n_estimators, random_state=42, n_jobs=-1)
return Pipeline(steps=[("prep", preprocessor), ("regressor", regressor)])
```

**El truco:** se entrena sobre `log1p(precio)`, porque los precios tienen cola larga (pocos inmuebles carísimos). Al predecir se deshace con `expm1`.

```python
# service.py · train
y = np.log1p(target_usd)
...
y_pred_usd = np.maximum(np.expm1(pipeline.predict(x_test)), 0.0)
```

## 4. Métricas (45 s)

| Métrica | Valor |
|---|---|
| R² | **0.81** |
| MAE | ~ 41 900 USD |
| MAPE | ~ 18.6 % |
| Train / test | 640 / 160 inmuebles (80/20) |

La pantalla también muestra la **importancia de variables** del bosque: el área y el distrito pesan más.

## 5. Demo (1 min)

1. Elegir Miraflores, departamento de 90 m², 2 dormitorios, y pulsar *Estimar*.
2. Cambiar a San Juan de Lurigancho con los mismos datos y comparar el precio por m².
3. Opcional: reentrenar con otro número de árboles y ver cómo cambian las métricas.

## 6. Limitaciones

- Dataset pequeño (800 filas): los distritos con pocos registros son menos confiables.
- No considera piso, vista ni acabados.

## Archivos

| Capa | Archivo |
|---|---|
| Modelo y limpieza | `backend/app/modules/lima_housing/service.py` |
| API | `GET /status`, `POST /train`, `POST /predict` |
| Artefactos | `backend/artifacts/lima_housing/model.joblib`, `metadata.json` |
| Pantalla | `frontend/src/modules/lima-housing/index.tsx` |

## Guion sugerido de 5 min

| Tiempo | Qué decir |
|---|---|
| 0:00 a 0:30 | Problema |
| 0:30 a 1:00 | Entradas y salida |
| 1:00 a 2:30 | Pipeline + truco del logaritmo |
| 2:30 a 3:15 | Métricas e importancia de variables |
| 3:15 a 4:30 | Demo comparando dos distritos |
| 4:30 a 5:00 | Limitaciones y cierre |
