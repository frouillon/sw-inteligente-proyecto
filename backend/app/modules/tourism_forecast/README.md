# 02 · Pronóstico de demanda turística (series temporales)

> Guía de exposición: arriba está la versión de **1 minuto**; abajo hay material extra por si hay tiempo o preguntas.


## Expo de 1 minuto

![Ejemplo: serie de Cusco](../../../../docs/img/expo/02_ejemplo_cusco.jpg)

*Ejemplo: serie de Cusco con su backtesting (punteado), pronóstico 2026/27 a 2028/29 e intervalo del 80 %. La franja roja es la pandemia.*

| Seg. | Qué decir |
|---|---|
| 0-15 | **Problema:** anticipar cuánta información turística pedirán los viajeros (comentarios del foro TripAdvisor Perú), en total y por región. |
| 15-30 | **Datos:** scraping propio de 32 700 mensajes. Las fechas vienen como "Hace N años", así que armamos ventanas anuales hacia atrás desde la extracción. |
| 30-50 | **Modelos:** 8 (naive, Holt, regresión con dummy COVID, Ridge autorregresivo...). Backtesting en los 3 últimos años y gana el de menor MAE. |
| 50-60 | **Resultado:** en el total gana Ridge AR (RelMAE 0.46, la mitad del error del naive) y pronostica unos 78 comentarios para 2026/27. |

![Serie total](../../../../docs/img/02_series_temporales.png)

**Código para mostrar:**

| Qué | Dónde |
|---|---|
| "Hace N años" -> ventana anual | `backend/scripts/preparar_series_turismo.py:26` y `:77` |
| Región desde la URL del hilo | `backend/scripts/preparar_series_turismo.py:39` |
| Regresión con dummy COVID | `backend/app/modules/tourism_forecast/models.py:79` |
| Ridge autorregresivo | `backend/app/modules/tourism_forecast/models.py:88` |
| Backtesting de origen móvil | `backend/app/modules/tourism_forecast/service.py:55` (línea clave `:62`) |
| Intervalo del 80 % | `backend/app/modules/tourism_forecast/service.py:106` |

---

## Material extra (si hay tiempo o preguntas)

## 1. El problema (30 s)

iPerú, PromPerú, municipalidades y agencias necesitan **anticipar cuánta información turística van a pedir los viajeros** para planificar contenidos, guías y personal. El foro de TripAdvisor Perú funciona como termómetro: cada comentario es una consulta o una respuesta.

**Pregunta:** ¿cuántos comentarios tendrá el foro en las próximas 3 ventanas anuales (2026/27 a 2028/29), en total, por región y por tipo de mensaje?

## 2. Los datos (45 s)

- Fuente: **scraping propio** con Selenium (`datos/scraper_completo.py`), con 32 700 mensajes y unos 4 700 hilos.
- Es el mismo corpus del notebook de *Metodología técnica* (BERTopic + sentimientos), como pidió el docente.
- **El detalle clave:** TripAdvisor no da la fecha exacta, solo "Hace 7 años". Por eso la unidad de tiempo es una **ventana anual contada hacia atrás desde la fecha de extracción** (11-jun-2026), no el año calendario.

```python
# backend/scripts/preparar_series_turismo.py
m = re.match(r"hace (\d+) años?", f)          # "Hace 7 años" -> N = 7
...
df["anio_cierre"] = anio_ext - df["N"]          # ventana 2018/19 = jun-2018 a jun-2019
```

- Los mensajes originales no traen fecha: heredan la antigüedad de la respuesta más antigua de su hilo.
- La región se saca de la URL del hilo (`...-Cusco_Cusco_Region.html` -> Cusco).

## 3. Los 8 modelos (1 min 30 s)

Todos en `models.py`. La mayoría trabaja en `log1p` para no predecir valores negativos.

| Modelo | Idea en una línea |
|---|---|
| Naive | El próximo año será igual al último |
| Deriva | Prolonga la pendiente promedio de toda la serie |
| Media móvil (3) | Promedio de los 3 últimos años |
| SES | Suavizado exponencial simple (alfa por grilla) |
| Holt amortiguado | Nivel + tendencia que se va "frenando" (phi < 1) |
| AR(1) | Cada año depende linealmente del anterior |
| Regresión con intervención | Tendencia lineal + **dummy COVID** (2020/21) |
| Ridge autorregresivo | Ridge con los 2 años previos + tiempo |

El fragmento más interesante es la regresión con la dummy de la pandemia:

```python
# models.py
def m_regresion(y, t, h):
    X = np.column_stack([t, np.isin(t, COVID)])       # tiempo + 1 si fue año COVID
    reg = LinearRegression().fit(X, _log(y))
    t_fut = t[-1] + np.arange(1, h + 1)
    return _exp(reg.predict(np.column_stack([t_fut, np.zeros(h)])))  # futuro sin COVID
```

## 4. ¿Cómo elige el mejor? Backtesting (1 min)

**Rolling origin**: para cada una de las 3 últimas ventanas, el modelo se entrena solo con el pasado y predice 1 paso. Gana el de **menor MAE**.

```python
# service.py
preds = [pronosticar(m, y[:i], t[:i], 1)[0] for i in range(len(y) - N_TEST, len(y))]
```

- **sMAPE**: error porcentual simétrico.
- **RelMAE** = MAE del modelo / MAE del naive. Si es menor que 1, el modelo le gana a "no hacer nada".
- **Intervalo al 80 %**: `pronóstico ± 1.2816 · RMSE_backtest · √h`, que se abre con el horizonte.

Resultado en la serie total: **Ridge autorregresivo** gana (RelMAE 0.46) y predice unos 78 comentarios para 2026/27.

## 5. Demo (1 min)

1. Abrir el módulo 02: se carga la serie total y el mejor modelo automáticamente.
2. Señalar el pico 2016/17, la caída por pandemia (franja roja) y la línea punteada del backtesting.
3. Cambiar la serie a **Cusco** y comentar que el mejor modelo cambia según la serie.
4. Forzar un modelo malo (Media móvil) y mostrar que su RelMAE es mayor que 1.

## 6. Limitaciones (para preguntas)

- Solo 11 puntos por serie: los modelos tienen que ser simples.
- 2025/26 está incompleta en la práctica (hilos recientes con pocas respuestas), así que la serie cae al final.
- Los cortes por macrotema y sentimiento del notebook necesitan `resultados_finales.csv` (BERTopic + pysentimiento, en Colab con GPU). Aquí van total, región y tipo de mensaje.
- El ARIMA con AICc del notebook se reemplazó por un AR(1) para no añadir `statsmodels`.

## Archivos

| Capa | Archivo |
|---|---|
| Preparación de datos | `backend/scripts/preparar_series_turismo.py` -> `backend/data/tourism_forecast/series.json` |
| Modelos | `backend/app/modules/tourism_forecast/models.py` |
| Backtesting y pronóstico | `backend/app/modules/tourism_forecast/service.py` |
| API | `GET /status`, `POST /forecast` en `router.py` |
| Pantalla | `frontend/src/modules/tourism-forecast/index.tsx` (gráfico SVG propio) |
| Notebook original | `notebooks/Series_Temporales_..._20130037.ipynb` |

## Guion largo (5 min, opcional)

| Tiempo | Qué decir |
|---|---|
| 0:00 a 0:30 | Problema y pregunta |
| 0:30 a 1:15 | Datos y el truco de las ventanas "Hace N años" |
| 1:15 a 2:45 | Modelos: tabla + fragmento de la dummy COVID |
| 2:45 a 3:45 | Backtesting, RelMAE e intervalo |
| 3:45 a 4:45 | Demo en vivo |
| 4:45 a 5:00 | Una limitación y cierre |
