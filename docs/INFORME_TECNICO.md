# Informe técnico de desarrollo — ML-LAB // UNMSM

**Curso:** Software Inteligente · **Universidad Nacional Mayor de San Marcos**
**Repositorio:** <https://github.com/frouillon/sw-inteligente-proyecto>

## Resumen

ML-LAB es una aplicación web modular que integra cinco componentes de inteligencia artificial,
cada uno orientado a un problema real del Perú: tasación inmobiliaria en Lima, pronóstico de la
demanda de información turística, reconocimiento de billetes, focalización territorial de carencias de
vivienda y resumen automático de textos. Los cinco comparten una misma arquitectura: una API
FastAPI que expone cada modelo como un servicio independiente y una interfaz React que los
presenta en un único laboratorio. El sistema combina técnicas de aprendizaje supervisado
(regresión y clasificación), no supervisado (clustering), aprendizaje profundo (redes
convolucionales y transformers) y pronóstico con series temporales.

---

## 1. Descripción de funcionalidades de la aplicación

### 1.1 Funcionalidades generales

| Funcionalidad | Descripción |
|---------------|-------------|
| Laboratorio modular | Barra lateral con los cinco módulos; cada uno se abre sin recargar la página |
| API REST documentada | Cada módulo expone `GET /status` y una o más acciones (`predict`, `train`, `forecast`, `summarize`); documentación OpenAPI automática en `/docs` |
| Validación de entradas | Todas las peticiones se validan con esquemas Pydantic (tipos, rangos y coherencia) y devuelven mensajes de error en español |
| Carga de modelos al iniciar | Los modelos entrenados se cargan una sola vez al arrancar la API; el módulo 05 se carga de forma diferida al primer uso |
| Extensibilidad | Agregar un módulo requiere una carpeta en el backend, una en el frontend y una línea en el registro de módulos |

### 1.2 Módulo 01 · Tasación inmobiliaria de Lima

- **Predicción del precio de venta** (USD y soles) a partir de distrito, tipo de inmueble, área,
  dormitorios, baños, cocheras y antigüedad.
- **Rango de mercado** (precio ± MAE) y **comparación con la mediana del distrito** por m².
- **Reentrenamiento desde la interfaz** eligiendo el número de árboles; muestra R², MAE, RMSE,
  MAPE, tiempo e **importancia de variables**.
- **Ingesta flexible de CSV**: detecta columnas por nombre en español o inglés y limpia formatos
  de precio («USD 250,000», «S/ 900 000»), área y antigüedad.
- Endpoints: `GET /status`, `POST /train`, `POST /predict`.

### 1.3 Módulo 02 · Pronóstico de demanda turística (series temporales)

- **Series anuales** del foro TripAdvisor Perú: total, por región de destino (Cusco, Lima, Perú
  general, Piura, Ica, Arequipa, Puno, etc.) y por tipo de mensaje (consultas y respuestas).
- **Eje temporal reconstruido**: las fechas «Hace N años» se convierten en ventanas anuales
  contadas hacia atrás desde la fecha de extracción estimada (11-jun-2026).
- **8 modelos**: naive, deriva, media móvil, SES, Holt amortiguado, AR(1), regresión con dummy de
  pandemia y Ridge autorregresivo.
- **Backtesting de origen móvil** en las 3 últimas ventanas (MAE, RMSE, sMAPE, RelMAE) y
  **selección automática** del mejor modelo por serie.
- **Pronóstico a 1-5 ventanas** con intervalo del 80 % y lectura de tendencia.
- Endpoints: `GET /status`, `POST /forecast`.

### 1.4 Módulo 03 · Clasificación de billetes peruanos

- **Carga de imagen** por arrastrar y soltar o selector (JPEG/PNG, ≤ 10 MB), con verificación
  del tipo real del archivo por su firma binaria.
- **Clasificación en 16 clases**: denominación (10, 20, 50, 100) × lado (anverso, reverso) ×
  serie (antigua, nueva), con confianza y **top 5**.
- **Alerta de baja confianza** (< 80 %).
- **Panel de métricas**: accuracy y macro-F1 de prueba y matriz de confusión (conteos o
  normalizada).
- Endpoints: `GET /status`, `POST /predict`.

### 1.5 Módulo 04 · Segmentación de distritos del Perú

- **Mapa coroplético interactivo** de 1 874 distritos (zoom, arrastre, tooltip) coloreado por
  prioridad o por indicador, con filtros por departamento, provincia y búsqueda.
- **Perfiles de clúster**: tamaño, viviendas, perfil promedio y carencias principales.
- **Evaluación de un distrito nuevo**: asigna el clúster más cercano, calcula índice de
  déficit, distancia al centroide, percentil y **detección de atípicos** (distancia > p95), y
  compara cada carencia con su clúster y con el promedio nacional.
- Endpoints: `GET /status`, `GET /districts`, `GET /geojson`, `POST /predict`.

### 1.6 Módulo 05 · Resumen abstractivo de texto

- **Resumen abstractivo** en español de textos de hasta 20 000 caracteres.
- **Segmentación en oraciones** (NLTK) y **fragmentación** de textos largos, resumiendo cada
  fragmento y uniendo los resultados.
- **Parámetros de generación** configurables: longitud máxima/mínima, beams, palabras por fragmento.
- **Evaluación ROUGE-1/2/L** frente a un resumen de referencia opcional.
- **Estadísticas**: compresión, palabras, oraciones, fragmentos, tiempo y dispositivo.
- Endpoints: `GET /status`, `POST /summarize`.

---

## 2. Arquitectura de software inteligente

### 2.1 Vista general

La aplicación sigue una arquitectura **cliente-servidor en capas**, con un backend organizado
como **monolito modular**: cada módulo de IA es un paquete independiente con la misma estructura
interna (router → schemas → service → modelo).

```
┌──────────────────────────── CAPA DE PRESENTACIÓN (navegador) ────────────────────────────┐
│  React 18 + TypeScript + Vite                                                             │
│  App.tsx (barra lateral) ─► modulesRegistry.tsx ─► vista del módulo activo (01 … 05)       │
│  api/client.ts: cliente HTTP tipado (fetch + AbortController)                             │
└───────────────────────────────────────────┬───────────────────────────────────────────────┘
                                            │ HTTP/JSON  /api/modules/<id>/...  (proxy Vite)
┌───────────────────────────────────────────▼─────────── CAPA DE SERVICIOS (FastAPI) ───────┐
│  app/main.py: CORS, ciclo de vida (carga de modelos), /api/health, registro de routers    │
│  ┌──────────┬───────────────┬───────────────┬────────────────┬──────────────────┐        │
│  │ 01 lima_ │ 02 tourism_   │ 03 image_     │ 04 district_   │ 05 text_         │ router │
│  │ housing  │ forecast      │ classification│ clusters       │ summarization    │ schemas│
│  └────┬─────┴──────┬────────┴──────┬────────┴───────┬────────┴────────┬─────────┘ service│
└───────┼────────────┼───────────────┼────────────────┼─────────────────┼──────────────────┘
┌───────▼────────────▼───────────────▼────────────────▼─────────────────▼── CAPA DE IA ─────┐
│ Random Forest │ 8 modelos de series │ CNN MobileNetV2 │ StandardScaler + │ mT5 XLSum      │
│ (scikit-learn)│ + backtesting       │ (TensorFlow)    │ KMeans (k = 3)   │ (PyTorch / HF) │
└───────┬───────┴──────────┬──────────┴────────┬────────┴────────┬─────────┴───────┬────────┘
┌───────▼──────────────────▼───────────────────▼─────────────────▼─────────────────▼────────┐
│ CAPA DE DATOS Y ARTEFACTOS                                                                │
│ model.joblib · metadata.json │ series.json (foro)  │ .keras · métricas │ CSV + GeoJSON +   │
│ CSV (opcional)               │ Excel TripAdvisor   │ particiones       │ parámetros JSON   │
│                                                                        │ caché Hugging Face│
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

**Flujo de una petición:** el usuario interactúa con la vista → `client.ts` envía JSON (o
`multipart/form-data` para imágenes) → Vite redirige `/api` al puerto 8000 → el **router** del
módulo valida con su **schema** Pydantic → el **service** ejecuta el modelo (ya cargado en
memoria) → la respuesta JSON vuelve a la vista, que la representa con tablas, gráficos SVG y mapas.

### 2.2 Descripción de los componentes

#### A. Capa de presentación (frontend)

| Componente | Responsabilidad |
|------------|-----------------|
| `main.tsx` / `App.tsx` | Punto de entrada; renderiza la barra lateral y el módulo activo (estado local, sin recarga) |
| `registry/modulesRegistry.tsx` | Registro declarativo de módulos (id, etiqueta, ícono, estado READY/SLOT, componente). Es el único punto que se toca para agregar un módulo |
| `api/client.ts` | Tipos TypeScript de cada contrato de la API y funciones de acceso; normaliza los errores del backend a mensajes legibles; permite cancelar peticiones |
| `modules/<id>/index.tsx` | Vista de cada módulo: formularios controlados, estados de carga/error y visualizaciones propias (gráficos SVG, mapa d3-geo, matriz de confusión) sin librerías pesadas |
| `styles/global.css` + CSS por módulo | Sistema visual común (tema oscuro, variables CSS) con prefijo por módulo para evitar colisiones |

#### B. Capa de servicios (backend)

| Componente | Responsabilidad |
|------------|-----------------|
| `app/main.py` | Crea la aplicación FastAPI, configura CORS, registra los routers bajo `/api/modules/<id>` y, en el *lifespan*, carga los artefactos de cada módulo una única vez |
| `router.py` (por módulo) | Define los endpoints HTTP, traduce errores de dominio a códigos HTTP (400, 409, 413, 415) |
| `schemas.py` (por módulo) | Contratos de entrada/salida con Pydantic: tipos, rangos, validadores de coherencia |
| `service.py` (por módulo) | Lógica del modelo: carga de artefactos, preprocesamiento idéntico al del entrenamiento, inferencia y postprocesamiento. Es un *singleton* por módulo |

#### C. Capa de inteligencia (modelos)

**Módulo 01 — Regresión con Random Forest.**
*Entrada:* distrito y tipo (one-hot), área, dormitorios, baños, cocheras y antigüedad (imputación
por mediana). *Modelo:* `RandomForestRegressor` (100, 200 o 300 árboles) entrenado sobre `log(1 + precio)`
para reducir la asimetría de los precios; la salida se revierte con `exp(x) − 1`. *Evaluación:*
partición 80/20 con R² = 0.81, MAE = 41 909 USD, MAPE = 18.6 % (sobre la muestra sintética).
*Componentes auxiliares:* detector de columnas y limpiador de formatos para CSV reales;
generador de muestra sintética calibrada con precios de referencia por m² de 20 distritos.

**Módulo 02. Series temporales de demanda turística.**
1. *Preparación* (`scripts/preparar_series_turismo.py`): quita duplicados y textos de 5 palabras
   o menos y de más de 1000, convierte «Hace N años» y fechas exactas en ventanas anuales y asigna
   a los mensajes originales la antigüedad de la respuesta más antigua de su hilo. La región sale
   de la URL del hilo. Resultado: 13 series de 11 puntos (2015/16 a 2025/26).
2. *Modelos* (`models.py`): casi todos en escala `log1p`; SES y Holt se ajustan por grilla
   minimizando el SSE; la regresión incluye una dummy de la ventana COVID (2020/21).
3. *Backtesting*: predicción a 1 paso con origen móvil en las 3 últimas ventanas; gana el menor MAE.
4. *Intervalo*: `ŷ ± 1.2816 · RMSE_backtest · √h`.
   En la serie total gana Ridge autorregresivo (RelMAE 0.46 frente al naive).

**Módulo 03 — Red convolucional con transfer learning.**
*Arquitectura:* entrada RGB 224×224 → aumento de datos (rotación ±10°, traslación 5 %, zoom 10 %,
brillo ±20 %, contraste 20 %) → reescalado a [−1, 1] → **MobileNetV2** preentrenada en ImageNet →
*Global Average Pooling* → Dropout 0.3 → Dense 16 *softmax* (2.28 M parámetros).
*Entrenamiento:* fase 1 con la base congelada y fase 2 de ajuste fino de los bloques 14-16
(BatchNorm congelado), Adam y pesos de clase balanceados.
*Datos:* Peruvian Banknotes (Caytuiro-Silva, 2023): 6 568 imágenes de entrenamiento, 2 113 de
validación y 372 de prueba. *Resultados en prueba:* accuracy 89.8 %, macro-F1 89.7 %. Se comparó
con ResNet50V2 (macro-F1 84.8 %) y con clasificadores clásicos sobre *embeddings* (regresión
logística 72.9 %, SVM 69.9 %).

**Módulo 04 — Clustering KMeans.**
*Variables:* 10 porcentajes de carencia por distrito (agua por red, continuidad del agua,
alcantarillado, alumbrado, cocina contaminante, internet, celular, piso de tierra, paredes no
nobles, techo precario) derivados del Censo INEI 2017. *Preprocesamiento:* recorte a [0, 100] y
estandarización (z-score) ajustada con train + validación (1 581 distritos). *Modelo:* KMeans,
k = 3, k-means++, 20 inicializaciones. *Evaluación en prueba:* Silhouette 0.315, Davies-Bouldin
1.20, Calinski-Harabasz 158.5; estabilidad con validación cruzada (ARI 0.90). *Clasificación de
nuevos distritos:* centroide más cercano en distancia euclidiana y umbral de atipicidad en el p95
de las distancias de entrenamiento.

**Módulo 05 — Transformer secuencia a secuencia.**
*Modelo:* **mT5 multilingüe** ajustado en el corpus **XLSum** (resúmenes de noticias de BBC en
45 idiomas, incluido español), cargado con Hugging Face Transformers sobre PyTorch.
*Pipeline:* limpieza → segmentación en oraciones (NLTK, español) → fragmentos de hasta *N*
palabras → generación con *beam search* por fragmento → unión. *Evaluación:* ROUGE-1, ROUGE-2 y
ROUGE-L contra una referencia opcional.

#### D. Capa de datos y artefactos

| Módulo | Artefactos | Origen |
|--------|-----------|--------|
| 01 | `model.joblib`, `metadata.json`; CSV opcional | Muestra sintética calibrada (o CSV del usuario) |
| 02 | `series.json` (13 series anuales) | Foro TripAdvisor Perú, scraping propio (32 700 mensajes, 2026) |
| 03 | modelo `.keras`, `class_names.json`, `metrics.json`, `particiones.csv` | Mendeley Data, DOI 10.17632/22jmt8xhpn.1 |
| 04 | dataset de distritos, perfiles, `parametros_modelo.json`, GeoJSON | Censo Nacional INEI 2017 |
| 05 | caché de Hugging Face (~2.3 GB) | `csebuetnlp/mT5_multilingual_XLSum` |

Los scripts de `backend/scripts/` permiten **reproducir** los modelos: reentrenamiento de la CNN
(arquitectura idéntica a la publicada), reentrenamiento del KMeans (99.4 % de coincidencia con el
modelo publicado) y reconstrucción de las series del foro desde el Excel scrapeado.

### 2.3 Decisiones de diseño

1. **Un servicio por modelo, una sola API.** Facilita el trabajo en paralelo del equipo (cada
   integrante es dueño de su carpeta) sin el costo de operar microservicios.
2. **Carga única de modelos.** Los artefactos se cargan al iniciar; la inferencia responde en
   milisegundos (módulos 01, 02, 03, 04) o segundos (05).
3. **El preprocesamiento vive con el modelo.** En el módulo 03 la normalización y el aumento van
   dentro del grafo Keras; en el 04 los parámetros del escalador se guardan junto a los
   centroides. Así la inferencia no puede desalinearse del entrenamiento.
4. **Explicabilidad.** Cada módulo devuelve, además de la predicción, información para
   interpretarla: importancia de variables (01), backtesting de 8 modelos e intervalo del 80 % (02),
   top 5 y confianza (03), comparación con el clúster y atipicidad (04), ROUGE (05).
5. **El modelo se elige con datos, no a mano.** En el módulo 02 cada serie usa el modelo con
   menor MAE en un backtesting de origen móvil, y el intervalo sale del error de ese backtesting.

---

## 3. Tipo de población que puede usar el software inteligente

| Población | Módulos | Uso concreto |
|-----------|---------|--------------|
| **Ciudadanos** | 01, 03, 05 | Estimar si el precio de un departamento es razonable antes de comprar o vender; verificar la denominación y serie de un billete (útil para personas con discapacidad visual, adultos mayores y turistas); resumir noticias o documentos largos |
| **Empresas (MYPE y medianas)** | 02, 01, 05 | Agencias de viaje y operadores turísticos que planifican personal y contenidos según la demanda esperada por destino; inmobiliarias y corredores que necesitan una tasación rápida de referencia; áreas legales o comerciales que resumen bases e informes |
| **Instituciones financieras** | 01, 03 | Bancos y cajas para una valoración preliminar de garantías hipotecarias; cajeros, casas de cambio y comercios para el reconocimiento automático de billetes |
| **Gobierno** | 04, 02 | MIDIS, MVCS, gobiernos regionales y municipalidades para focalizar programas de agua, saneamiento, electrificación y vivienda por clúster y prioridad; PromPerú, iPerú y DIRCETUR para anticipar la demanda de información turística por región |
| **Instituciones académicas** | todos | Material didáctico que muestra cinco familias de técnicas de IA sobre datos peruanos, con sus métricas y su explicación |
| **ONG y cooperación** | 04, 05 | Priorizar intervenciones territoriales y resumir informes técnicos |

---

## 4. Ventajas del software inteligente frente a otros softwares existentes

| Necesidad | Alternativas existentes | Ventajas de ML-LAB |
|-----------|------------------------|--------------------|
| Tasación de inmuebles | Portales inmobiliarios (precios promedio por zona), tasación profesional (costosa y lenta), hojas de cálculo | Predicción individual por características en milisegundos; rango de error explícito y comparación con la mediana del distrito; importancia de variables; reentrenable con datos propios sin programar |
| Demanda de información turística | Estadísticas de llegadas (MINCETUR), Google Trends, reportes manuales | Usa la voz directa de los viajeros (foro), pronostica por región, compara 8 modelos con backtesting y da un intervalo de confianza; se actualiza volviendo a correr el scraper |
| Reconocimiento de billetes | Inspección visual manual, máquinas contadoras/validadoras de hardware dedicado, apps genéricas de reconocimiento de imágenes | Específico para billetes peruanos (incluye serie antigua y nueva y ambos lados); funciona con una foto de un teléfono o cámara común; informa confianza y top 5 y advierte cuando la foto es dudosa; corre localmente en CPU |
| Focalización territorial | Mapas de pobreza y tabulados del INEI, sistemas de consulta censal | Agrupa automáticamente distritos con **perfiles de carencia similares** (no solo un índice), propone prioridades por clúster, detecta distritos atípicos y clasifica distritos nuevos o actualizados sin rehacer el análisis |
| Resumen de textos | Resumidores extractivos en línea, asistentes de IA en la nube | Resumen **abstractivo** en español con un modelo abierto que puede ejecutarse **en local**, sin enviar documentos sensibles a terceros ni pagar por uso; parámetros ajustables y evaluación ROUGE integrada |
| **Plataforma en conjunto** | Herramientas aisladas, cada una con su interfaz y su costo | Una sola aplicación, gratuita y de código abierto, con interfaz unificada en español, API documentada para integrarse con otros sistemas y arquitectura que permite añadir modelos nuevos con cambios mínimos |

---

## 5. Limitaciones y trabajo futuro

- **Módulo 01:** se entrena con una muestra sintética calibrada porque no se encontró un dataset
  abierto de precios de **venta** en Lima con las variables necesarias; sus métricas no miden el
  error real de mercado. Basta con colocar un CSV real para reentrenarlo.
- **Módulo 02:** solo 11 puntos anuales por serie, fechas relativas («Hace N años») y una última
  ventana con pocos mensajes; los cortes por macrotema y sentimiento del notebook requieren la
  salida de BERTopic, que no se incluye en la app.
- **Módulo 03:** reconoce denominación, lado y serie; **no verifica autenticidad** (billetes falsos).
- **Módulo 04:** usa el Censo 2017; debe actualizarse con el próximo censo.
- **Módulo 05:** el modelo pesa ~2.3 GB y en CPU tarda varios segundos por fragmento. Como todo
  modelo abstractivo, puede **alucinar** datos que no están en el texto (en la prueba con el texto
  de ejemplo agregó una universidad que no se menciona), por lo que el resumen debe revisarse.
- **Trabajo futuro:** despliegue con contenedores, autenticación de usuarios, datos reales para
  el módulo 01, scraping periódico del foro para el módulo 02 y uso de GPU.

## Referencias

- Caytuiro-Silva, N. (2023). *Peruvian Banknotes* [Dataset]. Mendeley Data. DOI 10.17632/22jmt8xhpn.1.
- Hasan, T. et al. (2021). *XL-Sum: Large-Scale Multilingual Abstractive Summarization for 44 Languages*. Findings of ACL.
- Sandler, M. et al. (2018). *MobileNetV2: Inverted Residuals and Linear Bottlenecks*. CVPR.
- INEI (2018). *Censos Nacionales 2017: XII de Población, VII de Vivienda y III de Comunidades Indígenas*.
- Hyndman, R. J. y Athanasopoulos, G. (2021). *Forecasting: Principles and Practice* (3.ª ed.). OTexts.
- Breiman, L. (2001). *Random Forests*. Machine Learning, 45(1).
