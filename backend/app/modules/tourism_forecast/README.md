# 02 · Pronóstico de demanda turística (series temporales)

> Ficha de apoyo para exponer: lo principal del módulo, el código que conviene mostrar y respuestas rápidas a posibles preguntas.

**En una frase:** pronostica cuántos comentarios tendrá el foro TripAdvisor Perú en los próximos años (en total y por región), comparando 8 modelos de series temporales.

## Datos clave

| | |
|---|---|
| **Problema** | iPerú, PromPerú, municipalidades y agencias necesitan anticipar cuánta información turística pedirán los viajeros para planificar contenidos y personal |
| **Dataset** | **Scraping propio** del foro TripAdvisor Perú con Selenium: **32 700 mensajes**, **4 709 hilos**. Mismo corpus del notebook de metodología técnica |
| **Series** | 13 series anuales de 11 puntos (2015/16 a 2025/26): total, 10 regiones y tipo de mensaje (consultas y respuestas) |
| **Técnica** | 8 modelos de series + backtesting de origen móvil |
| **Resultado** | En la serie total gana **Ridge autorregresivo**, con **RelMAE 0.46** (la mitad del error del naive) |
| **Salida** | Pronóstico a 1-5 años con intervalo del 80 % y tendencia (sube, baja, estable) |

## Lo principal a mencionar

- TripAdvisor no da fechas exactas, solo **"Hace N años"**: por eso se usan **ventanas anuales hacia atrás** desde la fecha de extracción (11-jun-2026).
- Se ve el **pico en 2016/17** y la **caída por la pandemia** en 2020/21.
- Se comparan **8 modelos**, de los más simples (naive) a Ridge con rezagos.
- El mejor modelo **no se elige a mano**: gana el de menor error en el backtesting.
- El intervalo de confianza sale del error real del backtesting.

## Cómo funciona

1. **Preparación** (`backend/scripts/preparar_series_turismo.py`): limpieza (duplicados, textos muy cortos o muy largos), conversión de fechas a ventanas anuales y región desde la URL del hilo.
2. **Modelos** (`models.py`): naive, deriva, media móvil, SES, Holt amortiguado, AR(1), regresión con dummy COVID y Ridge autorregresivo.
3. **Backtesting** (`service.py`): para cada uno de los 3 últimos años, se entrena con el pasado y se predice ese año.
4. **Pronóstico**: con el modelo ganador, más un intervalo del 80 %.

## Código para mostrar

**"Hace N años" a ventana anual** · `backend/scripts/preparar_series_turismo.py:26` y `:77`

```python
m = re.match(r"hace (\d+) años?", f)
if m:
    return int(m.group(1)), pd.NaT
...
df["anio_cierre"] = anio_ext - df["N"].astype(int)   # ventana 2018/19 = jun-2018 a jun-2019
```

*Qué resaltar:* el eje de tiempo se reconstruye a partir de fechas relativas.

**Regresión con dummy de la pandemia** · `backend/app/modules/tourism_forecast/models.py:79`

```python
X = np.column_stack([t, np.isin(t, COVID)])        # tiempo + 1 si fue año COVID
reg = LinearRegression().fit(X, _log(y))
t_fut = t[-1] + np.arange(1, h + 1)
return _exp(reg.predict(np.column_stack([t_fut, np.zeros(h)])))   # futuro sin COVID
```

*Qué resaltar:* el modelo "sabe" que 2020/21 fue un año atípico y no lo usa como tendencia.

**Backtesting de origen móvil** · `backend/app/modules/tourism_forecast/service.py:62`

```python
[pronosticar(m, y[:i], t[:i], 1)[0] for i in range(len(y) - N_TEST, len(y))]
```

*Qué resaltar:* cada modelo solo ve el pasado, igual que en un pronóstico real.

**Intervalo del 80 %** · `service.py:106`

```python
amp = Z_80 * rmse * np.sqrt(np.arange(1, horizonte + 1))   # se abre con el horizonte
```

## Resultados

![Serie de Cusco](../../../../docs/img/expo/02_ejemplo_cusco.jpg)

*Serie de Cusco: histórico, backtesting (línea punteada), pronóstico con intervalo del 80 % y la ventana de la pandemia en rojo.*

![Serie total y comparación de modelos](../../../../docs/img/02_series_temporales.png)

| Serie total | Valor |
|---|---|
| Mejor modelo | Ridge autorregresivo |
| MAE / sMAPE | 114.4 / 51.6 % |
| RelMAE | 0.46 |
| Pronóstico 2026/27 | ~78 comentarios |

## Preguntas probables

- **¿Por qué tan pocos puntos?** Las fechas solo tienen precisión anual; con 11 puntos se priorizan modelos simples y se evita el sobreajuste.
- **¿Qué es RelMAE?** El error del modelo dividido entre el del naive (repetir el último valor). Menor que 1 significa que el modelo aporta.
- **¿Por qué no ARIMA?** El notebook sí lo usa; en la app se reemplazó por un AR(1) para no añadir otra librería (statsmodels).
- **¿Y por macrotema o sentimiento?** Están en el notebook (BERTopic + pysentimiento); en la app van total, región y tipo de mensaje.

## Archivos del módulo

| Parte | Archivo |
|---|---|
| Preparación de datos | `backend/scripts/preparar_series_turismo.py` |
| Series generadas | `backend/data/tourism_forecast/series.json` |
| Modelos | `backend/app/modules/tourism_forecast/models.py` |
| Backtesting y pronóstico | `backend/app/modules/tourism_forecast/service.py` |
| Notebooks | `notebooks/` (metodología técnica y series temporales) |
| Datos crudos y scraper | `datos/` |
| Pantalla | `frontend/src/modules/tourism-forecast/index.tsx` |
