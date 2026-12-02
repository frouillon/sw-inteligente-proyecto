# 01 · Tasación Lima (Random Forest)

> Ficha de apoyo para exponer: lo principal del módulo, el código que conviene mostrar y respuestas rápidas a posibles preguntas.

**En una frase:** estima el precio de venta de un inmueble en Lima a partir de sus características, con un Random Forest.

## Datos clave

| | |
|---|---|
| **Problema** | Sin una tasación profesional (cara y lenta), comprador y vendedor no tienen una referencia objetiva del precio |
| **Dataset** | Muestra sintética calibrada de **800 inmuebles** en **20 distritos**, con precios de referencia por m² de cada distrito (no hay un dataset abierto de ventas en Lima). Split 80/20 |
| **Variables** | Distrito, tipo de inmueble, área (m²), dormitorios, baños, cocheras y antigüedad |
| **Técnica** | Random Forest (regresión) dentro de un pipeline de scikit-learn |
| **Resultado** | **R² 0.81** · MAE ~41 900 USD · MAPE 18.6 % |
| **Salida** | Precio en USD y soles, precio por m², comparación con la mediana del distrito y rango ± MAE |
| **Quién lo usaría** | Compradores y vendedores, inmobiliarias, bancos (valor preliminar de una garantía) |

## Lo principal a mencionar

- El modelo aprende de las **características del inmueble**, no solo del promedio de la zona.
- Las variables de texto (distrito, tipo) se convierten a números con **one-hot**.
- Se entrena sobre el **logaritmo del precio**, porque pocos inmuebles muy caros distorsionarían el error.
- Lo que más pesa en el precio: **área (0.59)** y **distrito (0.21)**.
- Se puede reentrenar con un CSV de datos reales sin tocar código.

## Cómo funciona

1. Se cargan los datos y se limpian los formatos (precios tipo "USD 250,000", áreas, antigüedad).
2. El pipeline aplica one-hot a las categorías e imputa con la mediana los números faltantes.
3. El Random Forest se entrena con `log(precio)`.
4. Al predecir, el resultado se devuelve a dólares con `expm1` y se compara con la mediana del distrito.

## Código para mostrar

**Pipeline: preprocesamiento + Random Forest** · `backend/app/modules/lima_housing/service.py:511`

```python
preprocessor = ColumnTransformer(transformers=[
    ("cat", make_one_hot(), CATEGORICAL_FEATURES),                     # distrito, tipo
    ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), NUMERIC_FEATURES),
])
regressor = RandomForestRegressor(n_estimators=n_estimators, random_state=42, n_jobs=-1)
return Pipeline(steps=[("prep", preprocessor), ("regressor", regressor)])
```

*Qué resaltar:* todo el preprocesamiento vive dentro del pipeline, así que al predecir los datos se transforman igual que al entrenar.

**Entrenar con logaritmo y volver a dólares** · `service.py:620` y `service.py:738`

```python
y = np.log1p(target_usd)                                  # entrenamiento
...
raw_log = float(self.model.predict(row)[0])
prediction_usd = max(0.0, float(np.expm1(raw_log)))      # predicción en USD
```

*Qué resaltar:* el logaritmo controla la cola larga de precios.

**Importancia de variables** · `service.py:477`

```python
values = pipeline.named_steps["regressor"].feature_importances_
```

*Qué resaltar:* el bosque indica qué variables usa más para decidir; se agrupan las columnas one-hot por variable original.

## Resultados

![Ejemplo: departamento en Miraflores](../../../../docs/img/expo/01_ejemplo_miraflores.jpg)

*Departamento de 95 m² en Miraflores (2 dormitorios, 2 baños, 1 cochera, 12 años): **USD 218 661**, un 17.5 % bajo la mediana del distrito por m².*

| Métrica | Valor |
|---|---|
| R² | 0.81 |
| MAE | ~41 900 USD |
| MAPE | 18.6 % |
| Train / test | 640 / 160 |

## Preguntas probables

- **¿Por qué Random Forest y no regresión lineal?** El precio no crece en línea recta con el área ni con el distrito; los árboles capturan esas interacciones sin definirlas a mano.
- **¿Los datos son reales?** Son sintéticos calibrados con precios reales por m². Las métricas miden qué tan bien aprende el modelo, no el error real de mercado.
- **¿Qué mejorarías?** Datos reales de mercado y variables como piso, vista y acabados.

## Archivos del módulo

| Parte | Archivo |
|---|---|
| Modelo, limpieza y predicción | `backend/app/modules/lima_housing/service.py` |
| Endpoints | `backend/app/modules/lima_housing/router.py` (`/status`, `/train`, `/predict`) |
| Modelo entrenado | `backend/artifacts/lima_housing/model.joblib` |
| Pantalla | `frontend/src/modules/lima-housing/index.tsx` |
