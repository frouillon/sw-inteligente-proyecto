# Manual de instalación — ML-LAB // UNMSM

Guía paso a paso para instalar y ejecutar la aplicación en una computadora local. Para usarla,
consulta el [manual de usuario](MANUAL_USUARIO.md).


## 1. Requisitos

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

## 2. Obtener el código

```powershell
git clone https://github.com/frouillon/sw-inteligente-proyecto.git
cd sw-inteligente-proyecto
```

## 3. Backend (API FastAPI, puerto 8000)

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

## 4. Frontend (React + Vite, puerto 5173)

En otra terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. Vite redirige las llamadas `/api/*` al backend del puerto 8000, por
lo que **las dos terminales deben estar abiertas** a la vez.

Para generar la versión de producción: `npm run build` (queda en `frontend/dist/`).

## 5. Qué carga cada módulo al arrancar

| Módulo | Artefactos incluidos en el repositorio | Descargas en el primer uso |
|--------|----------------------------------------|----------------------------|
| 01 | `backend/artifacts/lima_housing/model.joblib` | — |
| 02 | `backend/data/tourism_forecast/series.json` (series del foro TripAdvisor) | — |
| 03 | `backend/artifacts/image_classification/*.keras` | — |
| 04 | `backend/data/district_clusters/*` (dataset, parámetros, GeoJSON) | — |
| 05 | — | modelo `csebuetnlp/mT5_multilingual_XLSum` (~2.3 GB) y `punkt` de NLTK |

El primer resumen del módulo 05 tarda varios minutos porque descarga el modelo a la caché de
Hugging Face (`%USERPROFILE%\.cache\huggingface`). Para descargarlo antes:

```powershell
python -c "from transformers import AutoModelForSeq2SeqLM, AutoTokenizer; n='csebuetnlp/mT5_multilingual_XLSum'; AutoTokenizer.from_pretrained(n, use_fast=False); AutoModelForSeq2SeqLM.from_pretrained(n)"
```

## 6. Scripts opcionales (desde `backend/`)

| Script | Para qué sirve |
|--------|----------------|
| `python scripts/preparar_series_turismo.py ../datos/foro_tripadvisor_completo.xlsx` | Reconstruye las series del módulo 02 desde el Excel del foro |
| `python scripts/entrenar_billetes.py --dataset-dir RUTA` | Reentrena el modelo del módulo 03 con el dataset [Peruvian Banknotes](https://data.mendeley.com/datasets/22jmt8xhpn/1) |
| `python scripts/export_image_metrics.py --dataset-dir RUTA` | Recalcula las métricas de prueba del módulo 03 |
| `python scripts/entrenar_clusters.py` | Reentrena el KMeans del módulo 04 y lo compara con el publicado |

El módulo 01 se reentrena desde la interfaz (botón **Reentrenar**). Para usar datos reales, copia
un CSV en `backend/data/lima_housing/` (formato en [su README](../backend/data/lima_housing/README.md)).

## 7. Problemas frecuentes

| Síntoma | Causa y solución |
|---------|------------------|
| `No matching distribution found for numpy==2.5.5` | Estás en Python 3.11. Crea el entorno con `py -3.12 -m venv .venv`. |
| La interfaz dice «No se pudo contactar el servidor» | El backend no está corriendo o no está en el puerto 8000. |
| `Port 5173 is already in use` | Otro Vite está abierto; ciérralo (el puerto es fijo por el proxy). |
| `[Errno 10048]` al iniciar uvicorn | El puerto 8000 está ocupado; cierra el otro proceso o usa `--port 8001` y cambia `frontend/vite.config.ts`. |
| El módulo 05 tarda o falla en el primer resumen | Está descargando el modelo; requiere internet y ~2.3 GB libres. |
| Mensajes `oneDNN` / `GPU support is not available` al iniciar | Avisos informativos de TensorFlow en Windows; no son errores. |
