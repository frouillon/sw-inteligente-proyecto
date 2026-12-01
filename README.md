# ML-LAB // UNMSM — Laboratorio modular de software inteligente

Aplicación web que reúne cinco módulos de inteligencia artificial en una sola interfaz:

| # | Módulo | Técnica | Problema que resuelve |
|---|--------|---------|------------------------|
| 01 | Tasación Lima | Random Forest (regresión) | Estimar el precio de venta de un inmueble en Lima Metropolitana |
| 02 | Portafolio de concursos OECE | Lógica difusa (Mamdani) + algoritmo genético | Elegir a qué licitaciones públicas del Estado peruano postular |
| 03 | Clasificación de billetes | CNN, transfer learning MobileNetV2 | Reconocer denominación, lado y serie de un billete peruano desde una foto |
| 04 | Clústeres de distritos | KMeans (k = 3) | Segmentar los distritos del Perú por carencias de vivienda y servicios |
| 05 | Resumen abstractivo | Transformer mT5 (XLSum) | Resumir textos en español |

Documentación completa:

- [Manual de instalación](#manual-de-instalación) (este archivo)
- [Manual de usuario](docs/MANUAL_USUARIO.md)
- [Informe técnico](docs/INFORME_TECNICO.md)

---

## Manual de instalación

### 1. Requisitos

| Requisito | Versión | Notas |
|-----------|---------|-------|
| Python | **3.12** (64 bits) | `numpy 2.5` y `pandas 3.1` no se instalan en Python 3.11 |
| Node.js | 20 o superior (probado con 24) | incluye `npm` |
| Git | cualquiera | para clonar el repositorio |
| Disco | ~6 GB libres | TensorFlow, PyTorch y el modelo mT5 (~2.3 GB) |
| RAM | 8 GB recomendados | el módulo 05 carga un modelo de ~580 M parámetros |
| Internet | solo la primera vez | descarga de dependencias, del modelo mT5 y de recursos NLTK |

Sistemas probados: Windows 11. En Linux y macOS los pasos son iguales cambiando la activación del
entorno virtual (`source .venv/bin/activate`).

### 2. Obtener el código

```powershell
git clone https://github.com/frouillon/sw-inteligente-proyecto.git
cd sw-inteligente-proyecto
```

### 3. Backend (API FastAPI, puerto 8000)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> Si PowerShell bloquea `Activate.ps1`, ejecuta una vez
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` o usa `.venv\Scripts\activate.bat` desde `cmd`.

La instalación tarda varios minutos (TensorFlow ≈ 300 MB, PyTorch ≈ 200 MB).

Iniciar la API (desde `backend/`, con el entorno activado):

```powershell
uvicorn app.main:app --port 8000
```

Comprobación: abre <http://127.0.0.1:8000/api/health> → `{"status":"ok"}`.
La documentación interactiva de todos los endpoints está en <http://127.0.0.1:8000/docs>.

### 4. Frontend (React + Vite, puerto 5173)

En otra terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. Vite redirige las llamadas `/api/*` al backend del puerto 8000, por
lo que **las dos terminales deben estar abiertas** a la vez.

Para generar la versión de producción: `npm run build` (queda en `frontend/dist/`).

### 5. Qué carga cada módulo al arrancar

| Módulo | Artefactos incluidos en el repositorio | Descargas en el primer uso |
|--------|----------------------------------------|----------------------------|
| 01 | `backend/artifacts/lima_housing/model.joblib` | — |
| 02 | `backend/data/tender_portfolio/muestra_respaldo.parquet` (12 825 procesos OECE) | — |
| 03 | `backend/artifacts/image_classification/*.keras` | — |
| 04 | `backend/data/district_clusters/*` (dataset, parámetros, GeoJSON) | — |
| 05 | — | modelo `csebuetnlp/mT5_multilingual_XLSum` (~2.3 GB) y `punkt` de NLTK |

El primer resumen del módulo 05 tarda varios minutos porque descarga el modelo a la caché de
Hugging Face (`%USERPROFILE%\.cache\huggingface`). Para descargarlo antes:

```powershell
python -c "from transformers import AutoModelForSeq2SeqLM, AutoTokenizer; n='csebuetnlp/mT5_multilingual_XLSum'; AutoTokenizer.from_pretrained(n, use_fast=False); AutoModelForSeq2SeqLM.from_pretrained(n)"
```

### 6. Scripts opcionales (desde `backend/`)

| Script | Para qué sirve |
|--------|----------------|
| `python scripts/preparar_datos_oece.py` | Descarga el corte anual completo del OECE (~140 MB) para el módulo 02 |
| `python scripts/entrenar_billetes.py --dataset-dir RUTA` | Reentrena el modelo del módulo 03 con el dataset [Peruvian Banknotes](https://data.mendeley.com/datasets/22jmt8xhpn/1) |
| `python scripts/export_image_metrics.py --dataset-dir RUTA` | Recalcula las métricas de prueba del módulo 03 |
| `python scripts/entrenar_clusters.py` | Reentrena el KMeans del módulo 04 y lo compara con el publicado |

El módulo 01 se reentrena desde la interfaz (botón **Reentrenar**). Para usar datos reales, copia
un CSV en `backend/data/lima_housing/` (formato en [su README](backend/data/lima_housing/README.md)).

### 7. Problemas frecuentes

| Síntoma | Causa y solución |
|---------|------------------|
| `No matching distribution found for numpy==2.5.5` | Estás en Python 3.11. Crea el entorno con `py -3.12 -m venv .venv`. |
| La interfaz dice «No se pudo contactar el servidor» | El backend no está corriendo o no está en el puerto 8000. |
| `Port 5173 is already in use` | Otro Vite está abierto; ciérralo (el puerto es fijo por el proxy). |
| `[Errno 10048]` al iniciar uvicorn | El puerto 8000 está ocupado; cierra el otro proceso o usa `--port 8001` y cambia `frontend/vite.config.ts`. |
| El módulo 05 tarda o falla en el primer resumen | Está descargando el modelo; requiere internet y ~2.3 GB libres. |
| Mensajes `oneDNN` / `GPU support is not available` al iniciar | Avisos informativos de TensorFlow en Windows; no son errores. |

---

## Estructura del repositorio

```
backend/
  app/main.py                     API FastAPI: registra los 5 routers
  app/modules/<modulo>/           router.py (HTTP) · schemas.py (validación) · service.py (modelo)
  app/modules/tender_portfolio/core/   motor difuso, filtro y algoritmo genético del módulo 02
  artifacts/                      modelos entrenados (01, 03)
  data/                           datasets (01, 02, 04)
  scripts/                        entrenamiento y preparación de datos
frontend/
  src/App.tsx                     barra lateral y módulo activo
  src/registry/modulesRegistry.tsx  lista de módulos
  src/api/client.ts               cliente tipado de la API
  src/modules/<modulo>/           vista React de cada módulo
docs/                             manual de usuario, informe técnico y capturas
```

### Agregar un módulo nuevo

1. Backend: crea `backend/app/modules/<nombre>/` con `router.py`, `schemas.py` y `service.py`, y
   móntalo en `backend/app/main.py` con el prefijo `/api/modules/<id>`.
2. Frontend: crea `frontend/src/modules/<id>/index.tsx`, sus funciones en `src/api/client.ts` y
   una entrada en `src/registry/modulesRegistry.tsx`.
