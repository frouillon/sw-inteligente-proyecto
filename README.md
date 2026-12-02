# ML-LAB // UNMSM

**Laboratorio modular de software inteligente.** Es una aplicación web que reúne, en una sola
interfaz, cinco modelos de inteligencia artificial aplicados a problemas reales del Perú.

Proyecto final del curso **Software Inteligente** de la Universidad Nacional Mayor de San Marcos.

![Vista de la aplicación](docs/img/01_tasacion.jpg)

---

## ¿Qué hace?

| # | Módulo | ¿Qué problema resuelve? | Técnica de IA |
|---|--------|-------------------------|---------------|
| 01 | **Tasación Lima** | Estima el precio de venta de un departamento, casa o dúplex en 20 distritos de Lima | Random Forest (regresión) |
| 02 | **Demanda turística (series temporales)** | Pronostica cuántas consultas tendrá el foro TripAdvisor Perú en los próximos años, en total y por región | 8 modelos de series + backtesting |
| 03 | **Clasificación de billetes** | Reconoce la denominación, el lado y la serie de un billete peruano a partir de una foto | Red convolucional (MobileNetV2) |
| 04 | **Clústeres de distritos** | Agrupa los 1 874 distritos del Perú según sus carencias de vivienda y servicios, en un mapa | KMeans (k = 3) |
| 05 | **Resumen abstractivo** | Resume textos largos en español con sus propias palabras | Transformer mT5 (XLSum) |

---

## Inicio rápido

Necesitas **Python 3.12** y **Node.js 20 o superior**. Usa **dos terminales**, una para el
backend y otra para el frontend, y déjalas abiertas a la vez.

**Terminal 1: backend (API en el puerto 8000)**

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

**Terminal 2: frontend (interfaz en el puerto 5173)**

```powershell
cd frontend
npm install
npm run dev
```

Abre **<http://localhost:5173>** y elige un módulo en la barra lateral.

> La primera instalación tarda varios minutos porque descarga TensorFlow y PyTorch. El
> **primer** resumen del módulo 05 descarga además el modelo mT5 (~2.3 GB), así que necesita
> internet. Los pasos completos y la solución de problemas están en el
> [manual de instalación](docs/MANUAL_INSTALACION.md).

---

## Fichas de apoyo para exponer

Cada módulo tiene un `README.md` que sirve de **ficha de apoyo para exponer**: datos clave (problema,
dataset, técnica y resultados), lo principal a mencionar, el código a mostrar con su archivo:línea,
capturas de un ejemplo y respuestas a posibles preguntas.

La presentación completa está en [`docs/expo/Presentacion_ML-LAB.pptx`](docs/expo/Presentacion_ML-LAB.pptx).

| Módulo | Guía |
|--------|------|
| 01 · Tasación Lima | [backend/app/modules/lima_housing/README.md](backend/app/modules/lima_housing/README.md) |
| 02 · Demanda turística | [backend/app/modules/tourism_forecast/README.md](backend/app/modules/tourism_forecast/README.md) |
| 03 · Billetes | [backend/app/modules/image_classification/README.md](backend/app/modules/image_classification/README.md) |
| 04 · Clústeres | [backend/app/modules/district_clusters/README.md](backend/app/modules/district_clusters/README.md) |
| 05 · Resumen | [backend/app/modules/text_summarization/README.md](backend/app/modules/text_summarization/README.md) |

Tip: puedes abrir un módulo directo con `http://localhost:5173/#<id>`, por ejemplo `#tourism-forecast`.

---

## Documentación

| Documento | Para qué sirve | Markdown | Word / PDF |
|-----------|----------------|----------|------------|
| **Manual de instalación** | Requisitos, instalación paso a paso y problemas frecuentes | [ver](docs/MANUAL_INSTALACION.md) | [docx](docs/entregables/Manual_de_Instalacion.docx) · [pdf](docs/entregables/Manual_de_Instalacion.pdf) |
| **Manual de usuario** | Cómo usar cada módulo e interpretar sus resultados, con capturas | [ver](docs/MANUAL_USUARIO.md) | [docx](docs/entregables/Manual_de_Usuario.docx) · [pdf](docs/entregables/Manual_de_Usuario.pdf) |
| **Informe técnico** | Funcionalidades, arquitectura, población objetivo, ventajas y limitaciones | [ver](docs/INFORME_TECNICO.md) | [docx](docs/entregables/Informe_Tecnico.docx) · [pdf](docs/entregables/Informe_Tecnico.pdf) |

Con el backend encendido, la documentación interactiva de la API está en
<http://127.0.0.1:8000/docs>.

---

## ¿Cómo funciona por dentro?

```
 Navegador (React + Vite, :5173)
   │  barra lateral → registro de módulos → vista del módulo activo
   │
   │  HTTP/JSON  /api/modules/<id>/...   (Vite lo redirige al puerto 8000)
   ▼
 API FastAPI (:8000) ── app/main.py registra un router por módulo
   │
   ├─ 01 lima_housing          → Random Forest        (scikit-learn)
   ├─ 02 tourism_forecast      → series temporales    (numpy / scikit-learn)
   ├─ 03 image_classification  → MobileNetV2          (TensorFlow)
   ├─ 04 district_clusters     → KMeans               (scikit-learn)
   └─ 05 text_summarization    → mT5 XLSum            (PyTorch / Hugging Face)
```

Todos los módulos siguen el mismo esquema. Si entiendes uno, entiendes los cinco:

| Capa | Archivo | Qué hace |
|------|---------|----------|
| Frontend | `frontend/src/modules/<id>/index.tsx` | La pantalla del módulo |
| Frontend | `frontend/src/api/client.ts` | Las funciones que llaman a la API, con sus tipos |
| Backend | `backend/app/modules/<modulo>/router.py` | Los endpoints HTTP |
| Backend | `backend/app/modules/<modulo>/schemas.py` | La validación de entradas y salidas |
| Backend | `backend/app/modules/<modulo>/service.py` | Carga el modelo y hace la predicción |

Los modelos se cargan **una sola vez** al iniciar la API, así que las predicciones son rápidas.

---

## Estructura del repositorio

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                      # crea la API y registra los 5 módulos
│   │   └── modules/
│   │       ├── lima_housing/            # 01
│   │       ├── tourism_forecast/        # 02 (models.py = los 8 modelos de series)
│   │       ├── image_classification/    # 03
│   │       ├── district_clusters/       # 04
│   │       └── text_summarization/      # 05
│   ├── artifacts/                       # modelos entrenados (01 y 03)
│   ├── data/                            # datasets (01, 02 y 04)
│   ├── scripts/                         # reentrenamiento y descarga de datos
│   └── requirements.txt
├── notebooks/                           # notebooks del módulo 02 (metodología y series)
├── datos/                               # foro TripAdvisor scrapeado + scraper
├── frontend/
│   └── src/
│       ├── App.tsx                      # barra lateral + módulo activo
│       ├── registry/modulesRegistry.tsx # lista de módulos del menú
│       ├── api/client.ts                # cliente de la API
│       └── modules/<id>/                # una carpeta por módulo
└── docs/
    ├── MANUAL_INSTALACION.md
    ├── MANUAL_USUARIO.md
    ├── INFORME_TECNICO.md
    ├── img/                             # capturas de pantalla
    └── entregables/                     # versiones .docx y .pdf
```

---

## Datos y modelos

| Módulo | Datos | ¿Viene en el repo? |
|--------|-------|--------------------|
| 01 | Muestra **sintética** calibrada de 800 inmuebles, porque no hay un dataset abierto de ventas en Lima. Puedes usar un CSV real siguiendo [este formato](backend/data/lima_housing/README.md) | ✅ modelo entrenado |
| 02 | **Foro TripAdvisor Perú** (scraping propio, 32 700 mensajes) resumido en `backend/data/tourism_forecast/series.json` | ✅ |
| 03 | [Peruvian Banknotes](https://data.mendeley.com/datasets/22jmt8xhpn/1), Mendeley Data (9 053 imágenes, 16 clases) | ✅ modelo entrenado (sin las imágenes) |
| 04 | **Censo INEI 2017**: 10 indicadores de carencia por distrito, más el GeoJSON del mapa | ✅ |
| 05 | Modelo preentrenado `csebuetnlp/mT5_multilingual_XLSum` | ❌ se descarga en el primer uso |

Para reentrenar o actualizar los modelos (ejecuta los scripts desde `backend/`):

```powershell
python scripts/entrenar_billetes.py --dataset-dir "RUTA\Peruvian Banknotes"   # módulo 03
python scripts/entrenar_clusters.py                                          # módulo 04
python scripts/preparar_series_turismo.py ../datos/foro_tripadvisor_completo.xlsx  # módulo 02
```

El módulo 01 se reentrena desde la interfaz con el botón **Reentrenar**.

---

## Cómo trabajar en el proyecto

### Flujo con Git

1. Actualiza tu copia: `git checkout main` y luego `git pull`.
2. Crea una rama para tu cambio: `git checkout -b mi-cambio`.
3. Haz commit y sube la rama: `git push -u origin mi-cambio`.
4. Abre un **Pull Request** hacia `main`. No subas cambios directamente a `main`: así evitamos
   pisarnos el trabajo entre nosotros.

### Agregar un módulo nuevo

1. **Backend:** copia la estructura de cualquier carpeta de `backend/app/modules/` (`router.py`,
   `schemas.py` y `service.py`) y registra el router en `backend/app/main.py` con el prefijo
   `/api/modules/<id>`.
2. **Frontend:** crea `frontend/src/modules/<id>/index.tsx`, agrega sus funciones en
   `src/api/client.ts` y añade una entrada en `src/registry/modulesRegistry.tsx`.
3. Si usas librerías nuevas, agrégalas a `backend/requirements.txt` con su versión exacta.

### Antes de abrir un PR

- `cd frontend` y luego `npm run build`: no debe dar errores de TypeScript.
- Levanta el backend y comprueba que <http://127.0.0.1:8000/api/health> responda.
- Prueba tu módulo en el navegador.

---

## Problemas frecuentes

| Problema | Solución |
|----------|----------|
| `No matching distribution found for numpy==2.5.5` | Estás usando Python 3.11. Crea el entorno con `py -3.12 -m venv .venv`. |
| «No se pudo contactar el servidor» en la interfaz | El backend no está corriendo en el puerto 8000. |
| PowerShell no deja ejecutar `Activate.ps1` | Ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| El módulo 05 tarda mucho la primera vez | Está descargando el modelo (~2.3 GB). Solo pasa una vez. |
| Mensajes `oneDNN` o `GPU support` al iniciar | Son avisos de TensorFlow, no errores. |

Hay más casos en el [manual de instalación](docs/MANUAL_INSTALACION.md#7-problemas-frecuentes).

---

## Tecnologías

**Backend:** Python 3.12 · FastAPI · Pydantic · scikit-learn · TensorFlow/Keras · PyTorch ·
Hugging Face Transformers · pandas · NLTK
**Frontend:** React 18 · TypeScript · Vite · d3-geo · lucide-react

## Equipo

| Módulo | Responsable (usuario de GitHub) |
|--------|--------------------------------|
| 01 · Tasación Lima, base del laboratorio | frouillon |
| 02 · Demanda turística (series temporales) | Sergio-Osorio09 |
| 03 · Clasificación de billetes | Alexander Villanueva |
| 04 · Clústeres de distritos | jose-lv |
| 05 · Resumen abstractivo | MaxSAVega |
