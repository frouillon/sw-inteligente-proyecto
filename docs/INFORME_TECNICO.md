# Informe técnico de desarrollo — ML-LAB // UNMSM

**Curso:** Software Inteligente · **Universidad Nacional Mayor de San Marcos**
**Repositorio:** <https://github.com/frouillon/sw-inteligente-proyecto>

## Resumen

ML-LAB es una aplicación web modular que integra cinco componentes de inteligencia artificial,
cada uno orientado a un problema real del Perú: tasación inmobiliaria en Lima, selección de
licitaciones públicas, reconocimiento de billetes, focalización territorial de carencias de
vivienda y resumen automático de textos. Los cinco comparten una misma arquitectura: una API
FastAPI que expone cada modelo como un servicio independiente y una interfaz React que los
presenta en un único laboratorio. El sistema combina técnicas de aprendizaje supervisado
(regresión y clasificación), no supervisado (clustering), aprendizaje profundo (redes
convolucionales y transformers) e inteligencia computacional (lógica difusa y algoritmos
genéticos).

---

## 1. Descripción de funcionalidades de la aplicación

### 1.1 Funcionalidades generales

| Funcionalidad | Descripción |
|---------------|-------------|
| Laboratorio modular | Barra lateral con los cinco módulos; cada uno se abre sin recargar la página |
| API REST documentada | Cada módulo expone `GET /status` y una o más acciones (`predict`, `train`, `optimize`, `summarize`); documentación OpenAPI automática en `/docs` |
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

### 1.3 Módulo 02 · Portafolio inteligente de concursos públicos (OECE)

- **Ficha técnica de la empresa**: rubro (palabras clave), categorías (bienes, servicios, obras),
  capacidad financiera, presupuesto de postulaciones, experiencia, personal, capacidad operativa
  y cobertura geográfica. Incluye tres empresas simuladas.
- **Filtro determinístico** de los concursos vigentes del OECE con un **embudo** que explica cada
  descarte (estado, categoría, contratación directa, monto, rubro, cobertura).
- **Sistema difuso #1 (compatibilidad)**: puntúa de 0 a 100 cada concurso factible con 6
  variables y 16 reglas, e informa la regla dominante.
- **Algoritmo genético** que elige la combinación de concursos (portafolio) a postular.
- **Sistema difuso #2 (riesgo del portafolio)**: evalúa cada combinación según cantidad de
  licitaciones, capital comprometido, personal requerido y choque de fechas; su salida entra al
  fitness del AG.
- **Validación del AG** frente a búsqueda exhaustiva, **barrido de λ** (aversión al riesgo),
  curva de riesgo por número de licitaciones y **explicación en lenguaje natural**.
- Endpoints: `GET /status`, `POST /optimize`.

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
│  │ 01 lima_ │ 02 tender_    │ 03 image_     │ 04 district_   │ 05 text_         │ router │
│  │ housing  │ portfolio     │ classification│ clusters       │ summarization    │ schemas│
│  └────┬─────┴──────┬────────┴──────┬────────┴───────┬────────┴────────┬─────────┘ service│
└───────┼────────────┼───────────────┼────────────────┼─────────────────┼──────────────────┘
┌───────▼────────────▼───────────────▼────────────────▼─────────────────▼── CAPA DE IA ─────┐
│ Random Forest │ Filtro → Difuso#1 → │ CNN MobileNetV2 │ StandardScaler + │ mT5 XLSum      │
│ (scikit-learn)│ AG ⇄ Difuso#2       │ (TensorFlow)    │ KMeans (k = 3)   │ (PyTorch / HF) │
└───────┬───────┴──────────┬──────────┴────────┬────────┴────────┬─────────┴───────┬────────┘
┌───────▼──────────────────▼───────────────────▼─────────────────▼─────────────────▼────────┐
│ CAPA DE DATOS Y ARTEFACTOS                                                                │
│ model.joblib · metadata.json │ parquet OECE (OCDS) │ .keras · métricas │ CSV + GeoJSON +   │
│ CSV (opcional)               │ API OECE (opcional) │ particiones       │ parámetros JSON   │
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

**Módulo 02 — Sistema híbrido difuso-evolutivo.**
1. *Adaptador OECE:* normaliza procesos en formato OCDS (descarga masiva o API en vivo) a una
   tabla única; estima la fecha de cierre y, para montos reservados, usa la mediana histórica de
   procesos adjudicados del mismo método y categoría.
2. *Filtro duro:* restricciones no graduales (estado, categoría, monto vs. capacidad, rubro,
   cobertura).
3. *Sistema difuso #1 (Mamdani):* 6 entradas (ratio monto/capacidad, experiencia relativa, días
   al cierre, afinidad textual, personal relativo, ubicación) con funciones triangulares y de
   hombro, 16 reglas, AND = mínimo, agregación por máximo y defuzzificación por centroide → 0-100.
4. *Algoritmo genético:* cromosoma binario (postular o no a cada uno de los Top-N candidatos),
   selección por torneo, cruce uniforme, mutación bit a bit, elitismo, operador de reparación
   (tope de 2 × capacidad operativa y presupuesto) y parada por paciencia.
5. *Sistema difuso #2 (riesgo):* 4 entradas del portafolio completo (cantidad / capacidad,
   capital, personal, choque de cierres) y una base de reglas en matriz donde la cantidad de
   licitaciones es el eje principal; el término EXCESIVA lleva el riesgo a CRÍTICO.
6. *Fitness:* `F = Σ compatibilidad · (1 − Riesgo/100)^λ` (o `Σ s − λ·R`).
   Con las tres empresas de ejemplo el AG alcanza el mismo fitness que la búsqueda exhaustiva
   evaluando entre el 4 % y el 38 % de las combinaciones posibles.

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
| 02 | `muestra_respaldo.parquet` (12 825 procesos) | Datos abiertos del OECE / SEACE (OCDS, 2026) |
| 03 | modelo `.keras`, `class_names.json`, `metrics.json`, `particiones.csv` | Mendeley Data, DOI 10.17632/22jmt8xhpn.1 |
| 04 | dataset de distritos, perfiles, `parametros_modelo.json`, GeoJSON | Censo Nacional INEI 2017 |
| 05 | caché de Hugging Face (~2.3 GB) | `csebuetnlp/mT5_multilingual_XLSum` |

Los scripts de `backend/scripts/` permiten **reproducir** los modelos: reentrenamiento de la CNN
(arquitectura idéntica a la publicada), reentrenamiento del KMeans (99.4 % de coincidencia con el
modelo publicado) y descarga completa de los datos del OECE.

### 2.3 Decisiones de diseño

1. **Un servicio por modelo, una sola API.** Facilita el trabajo en paralelo del equipo (cada
   integrante es dueño de su carpeta) sin el costo de operar microservicios.
2. **Carga única de modelos.** Los artefactos se cargan al iniciar; la inferencia responde en
   milisegundos (módulos 01, 03, 04) o segundos (02, 05).
3. **El preprocesamiento vive con el modelo.** En el módulo 03 la normalización y el aumento van
   dentro del grafo Keras; en el 04 los parámetros del escalador se guardan junto a los
   centroides. Así la inferencia no puede desalinearse del entrenamiento.
4. **Explicabilidad.** Cada módulo devuelve, además de la predicción, información para
   interpretarla: importancia de variables (01), reglas difusas activadas y explicación (02),
   top 5 y confianza (03), comparación con el clúster y atipicidad (04), ROUGE (05).
5. **La IA generativa no decide en el módulo 02.** Las decisiones las toman reglas difusas y un
   AG auditables; el texto explicativo se genera a partir de esos cálculos.

---

## 3. Tipo de población que puede usar el software inteligente

| Población | Módulos | Uso concreto |
|-----------|---------|--------------|
| **Ciudadanos** | 01, 03, 05 | Estimar si el precio de un departamento es razonable antes de comprar o vender; verificar la denominación y serie de un billete (útil para personas con discapacidad visual, adultos mayores y turistas); resumir noticias o documentos largos |
| **Empresas (MYPE y medianas)** | 02, 01, 05 | Proveedores del Estado que deben decidir a qué licitaciones postular sin exceder su capacidad financiera ni de personal; inmobiliarias y corredores que necesitan una tasación rápida de referencia; áreas legales o comerciales que resumen bases e informes |
| **Instituciones financieras** | 01, 03 | Bancos y cajas para una valoración preliminar de garantías hipotecarias; cajeros, casas de cambio y comercios para el reconocimiento automático de billetes |
| **Gobierno** | 04, 02 | MIDIS, MVCS, gobiernos regionales y municipalidades para focalizar programas de agua, saneamiento, electrificación y vivienda por clúster y prioridad; entidades de control para analizar la oferta de concursos |
| **Instituciones académicas** | todos | Material didáctico que muestra cinco familias de técnicas de IA sobre datos peruanos, con sus métricas y su explicación |
| **ONG y cooperación** | 04, 05 | Priorizar intervenciones territoriales y resumir informes técnicos |

---

## 4. Ventajas del software inteligente frente a otros softwares existentes

| Necesidad | Alternativas existentes | Ventajas de ML-LAB |
|-----------|------------------------|--------------------|
| Tasación de inmuebles | Portales inmobiliarios (precios promedio por zona), tasación profesional (costosa y lenta), hojas de cálculo | Predicción individual por características en milisegundos; rango de error explícito y comparación con la mediana del distrito; importancia de variables; reentrenable con datos propios sin programar |
| Búsqueda de licitaciones | Buscador del SEACE y servicios de alertas por palabra clave | No solo **encuentra** concursos: los **puntúa** según el perfil de la empresa y **optimiza el portafolio completo**, considerando que varios concursos seguros por separado pueden ser riesgosos juntos (capital, personal y fechas). Cada recomendación es explicable (reglas activadas, embudo de descartes) |
| Reconocimiento de billetes | Inspección visual manual, máquinas contadoras/validadoras de hardware dedicado, apps genéricas de reconocimiento de imágenes | Específico para billetes peruanos (incluye serie antigua y nueva y ambos lados); funciona con una foto de un teléfono o cámara común; informa confianza y top 5 y advierte cuando la foto es dudosa; corre localmente en CPU |
| Focalización territorial | Mapas de pobreza y tabulados del INEI, sistemas de consulta censal | Agrupa automáticamente distritos con **perfiles de carencia similares** (no solo un índice), propone prioridades por clúster, detecta distritos atípicos y clasifica distritos nuevos o actualizados sin rehacer el análisis |
| Resumen de textos | Resumidores extractivos en línea, asistentes de IA en la nube | Resumen **abstractivo** en español con un modelo abierto que puede ejecutarse **en local**, sin enviar documentos sensibles a terceros ni pagar por uso; parámetros ajustables y evaluación ROUGE integrada |
| **Plataforma en conjunto** | Herramientas aisladas, cada una con su interfaz y su costo | Una sola aplicación, gratuita y de código abierto, con interfaz unificada en español, API documentada para integrarse con otros sistemas y arquitectura que permite añadir modelos nuevos con cambios mínimos |

---

## 5. Limitaciones y trabajo futuro

- **Módulo 01:** se entrena con una muestra sintética calibrada porque no se encontró un dataset
  abierto de precios de **venta** en Lima con las variables necesarias; sus métricas no miden el
  error real de mercado. Basta con colocar un CSV real para reentrenarlo.
- **Módulo 02:** personal requerido, duración y fecha de cierre de cada concurso se **estiman**
  (los datos abiertos no los traen); la recomendación no reemplaza la lectura de las bases.
- **Módulo 03:** reconoce denominación, lado y serie; **no verifica autenticidad** (billetes falsos).
- **Módulo 04:** usa el Censo 2017; debe actualizarse con el próximo censo.
- **Módulo 05:** el modelo pesa ~2.3 GB y en CPU tarda varios segundos por fragmento. Como todo
  modelo abstractivo, puede **alucinar** datos que no están en el texto (en la prueba con el texto
  de ejemplo agregó una universidad que no se menciona), por lo que el resumen debe revisarse.
- **Trabajo futuro:** despliegue con contenedores, autenticación de usuarios, datos reales para
  el módulo 01, actualización automática diaria de concursos del OECE y uso de GPU.

## Referencias

- Caytuiro-Silva, N. (2023). *Peruvian Banknotes* [Dataset]. Mendeley Data. DOI 10.17632/22jmt8xhpn.1.
- Hasan, T. et al. (2021). *XL-Sum: Large-Scale Multilingual Abstractive Summarization for 44 Languages*. Findings of ACL.
- Sandler, M. et al. (2018). *MobileNetV2: Inverted Residuals and Linear Bottlenecks*. CVPR.
- INEI (2018). *Censos Nacionales 2017: XII de Población, VII de Vivienda y III de Comunidades Indígenas*.
- OECE. *Contrataciones Abiertas — datos en estándar OCDS*. <https://contratacionesabiertas.oece.gob.pe>
- Breiman, L. (2001). *Random Forests*. Machine Learning, 45(1).
