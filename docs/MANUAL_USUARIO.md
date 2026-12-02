# Manual de usuario — ML-LAB // UNMSM

Este manual explica cómo usar cada uno de los cinco módulos de la aplicación. Para instalarla y
ponerla en marcha, consulta el [manual de instalación](MANUAL_INSTALACION.md).

## 1. Ingreso y navegación

1. Con el backend y el frontend en ejecución, abre <http://localhost:5173> en el navegador
   (Chrome, Edge o Firefox actualizados).
2. A la izquierda está la **barra de módulos**. Cada módulo muestra la etiqueta **READY** cuando
   está disponible. Haz clic en un módulo para abrirlo; el seleccionado se resalta con una barra
   naranja.
3. Todos los módulos siguen el mismo patrón: **datos de entrada a la izquierda o arriba**, un
   **botón de acción** en naranja y los **resultados** a la derecha o abajo.
4. Si aparece el mensaje «No se pudo contactar el servidor», el backend no está corriendo
   (ver la sección de problemas frecuentes del manual de instalación).

---

## 2. Módulo 01 · Tasación Lima

**Para qué sirve:** estimar el precio de venta (USD y soles) de un departamento, casa o dúplex en
20 distritos de Lima Metropolitana.

![Módulo 01](img/01_tasacion.jpg)

### Pasos

1. Elige un distrito con los accesos rápidos (San Isidro, Miraflores, San Martín de Porres) o
   con la lista **Distrito**.
2. Elige el **Tipo de inmueble**.
3. Ajusta con los deslizadores el **Área total (m²)**, **Dormitorios**, **Baños**, **Cocheras** y
   **Antigüedad (años)**.
4. La tasación se recalcula automáticamente con cada cambio.

### Cómo leer el resultado

| Elemento | Significado |
|----------|-------------|
| Precio grande | Precio estimado en USD; debajo, su equivalente en soles (3.75 S/ por USD) |
| Rango estimado de mercado | Precio estimado ± el error medio absoluto (MAE) del modelo en la validación |
| Valor por m² vs. mediana del distrito | Compara el inmueble con el precio típico por m² del distrito; el porcentaje indica si está por encima o por debajo |
| Resultados del entrenamiento | Registros usados, R², error medio (MAE), error porcentual (MAPE) y tiempo |
| Importancia de variables | Cuánto pesa cada característica en la predicción |

### Reentrenar el modelo

1. Elige el número de **Árboles** (arriba a la derecha).
2. Pulsa **Reentrenar**. Al terminar se actualizan las métricas y la etiqueta muestra el nuevo R².

> **Importante:** mientras no se cargue un CSV real en `backend/data/lima_housing/`, el modelo se
> entrena con una muestra sintética calibrada. La interfaz lo indica bajo las métricas. Los
> precios son referenciales y no reemplazan una tasación profesional.

---

## 3. Módulo 02 · Demanda turística (series temporales)

**Para qué sirve:** pronosticar cuántos comentarios (consultas y respuestas) tendrá el foro de
TripAdvisor Perú en las próximas ventanas anuales, en total, por región de destino y por tipo de
mensaje. Sirve a iPerú, municipalidades y agencias para planificar contenidos y personal.

![Módulo 02 · pronóstico](img/02_series_temporales.png)

### Pasos

1. En **Serie** elige qué quieres pronosticar: el total del foro, una región (Cusco, Lima,
   Perú general, Piura, etc.) o el tipo de mensaje (consultas originales o respuestas).
2. En **Modelo** deja *Automático* para usar el que tuvo menor error en el backtesting, o fuerza
   uno de los 8 modelos para compararlo.
3. En **Horizonte** indica cuántas ventanas anuales quieres pronosticar (1 a 5).
4. El resultado se recalcula solo al cambiar cualquiera de los tres campos.

### Qué muestra

| Sección | Contenido |
|---------|-----------|
| **Indicadores** | Modelo usado, mejor modelo del backtesting, último valor real, primer pronóstico y tendencia (sube, baja o estable, con su variación %) |
| **Gráfico** | Serie histórica, predicciones del backtesting (línea punteada), pronóstico con su intervalo del 80 % y la ventana de la pandemia resaltada |
| **Pronóstico** | Tabla con el valor pronosticado y los límites inferior y superior por ventana |
| **Backtesting** | MAE, RMSE, sMAPE y RelMAE de los 8 modelos en las 3 últimas ventanas; el mejor lleva ★ |

### Recomendaciones

- Cada punto es una **ventana anual contada hacia atrás desde la extracción** (11-jun-2026),
  porque TripAdvisor solo muestra «Hace N años». La ventana 2025/26 va de junio 2025 a junio 2026.
- Si RelMAE es mayor que 1, ese modelo lo hace peor que repetir el último valor.
- Con solo 11 puntos por serie, toma el pronóstico como una tendencia y no como una cifra exacta.

---

## 4. Módulo 03 · Clasificación de billetes

**Para qué sirve:** reconocer en una foto la **denominación** (S/ 10, 20, 50, 100), el **lado**
(anverso o reverso) y la **serie** (antigua o nueva) de un billete peruano.

![Módulo 03 · clasificar](img/03_clasificar.jpg)

### Pasos

1. En la pestaña **Clasificar**, arrastra una foto al recuadro o haz clic para elegirla
   (JPEG o PNG, máximo 10 MB).
2. Pulsa **Clasificar billete**.
3. Para probar con otra foto pulsa **Nueva imagen**.

### Cómo leer el resultado

- **Clase predicha** con su **confianza** (probabilidad).
- **Top 5** de clases más probables.
- Si la confianza es menor a **80 %**, aparece un aviso de *baja confianza*: toma otra foto con
  mejor luz, el billete completo y sin reflejos.

### Métricas del modelo

La pestaña **Métricas del modelo** muestra la exactitud (*accuracy*, 89.8 %) y el *macro-F1*
(89.7 %) en el conjunto de prueba, y la **matriz de confusión** (en conteos o normalizada). La
diagonal verde son los aciertos; las celdas fuera de ella, las confusiones.

![Módulo 03 · métricas](img/03_metricas.jpg)

---

## 5. Módulo 04 · Clústeres de distritos

**Para qué sirve:** ver cómo se agrupan los 1 874 distritos del Perú según 10 carencias de
vivienda y servicios básicos (Censo 2017), y clasificar un distrito nuevo.

![Módulo 04 · mapa](img/04_mapa.jpg)

### Pestaña Mapa

1. Filtra por **Departamento** y **Provincia**, o busca un distrito por nombre o ubigeo.
2. En **Colorear por** elige la prioridad del clúster u otro indicador.
3. Pasa el cursor sobre el mapa para ver las carencias de un distrito; usa la rueda del ratón para
   acercar y arrastra para moverte. **Restablecer vista** vuelve a mostrar todo el Perú.
4. La tabla de la derecha lista los distritos filtrados (**Mostrar 200 más** carga el resto).

### Pestaña Clusters

Describe los tres grupos: **C0 · Agua + Vivienda (prioridad baja)**, **C1 · Vivienda +
Conectividad (media)** y **C2 · Agua + Energía (alta)**, con su número de distritos y viviendas,
su perfil promedio y sus carencias principales.

### Pestaña Evaluar distrito

1. Ingresa los 10 porcentajes de carencia (agua, saneamiento, energía, cocina, conectividad y
   vivienda) o pulsa **Aleatorizar valores**.
2. Pulsa **Clasificar distrito**.
3. El resultado indica el clúster asignado, su prioridad, el índice de déficit, la distancia al
   centroide y si es un **caso atípico** (más lejos que el 95 % de los distritos de entrenamiento),
   además de una comparación de cada carencia frente al clúster y al promedio nacional.

![Módulo 04 · evaluar](img/04_evaluar.jpg)

---

## 6. Módulo 05 · Resumen abstractivo

**Para qué sirve:** generar un resumen en español, redactado con palabras propias del modelo
(no copiando frases), de una noticia, informe o documento.

![Módulo 05](img/05_resumen.jpg)

### Pasos

1. Pega el texto en **Texto original** (hasta 20 000 caracteres / 3 500 palabras) o pulsa
   **Ejemplo**.
2. Opcional: escribe un resumen propio en **Referencia opcional para ROUGE** para medir qué tan
   parecido es el resumen generado.
3. Ajusta si quieres la **longitud máxima y mínima** (en tokens), el **número de beams** (más =
   mejor calidad pero más lento) y las **palabras por fragmento** (los textos largos se dividen en
   fragmentos que se resumen por separado).
4. Pulsa **Generar resumen**. **Limpiar** borra el formulario.

### Cómo leer el resultado

- **Resumen** generado.
- **Estadísticas**: palabras del original y del resumen, porcentaje de compresión, tiempo,
  número de oraciones y fragmentos, modelo y dispositivo (CPU/GPU).
- **ROUGE-1, ROUGE-2 y ROUGE-L** (solo si diste una referencia): 0 = nada en común, 1 = idéntico.

> El **primer** resumen tarda varios minutos porque descarga el modelo mT5 (~2.3 GB). Los
> siguientes tardan segundos.
