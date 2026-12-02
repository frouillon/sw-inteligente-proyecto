# 03 · Clasificación de billetes peruanos (MobileNetV2)

> Ficha de apoyo para exponer: lo principal del módulo, el código que conviene mostrar y respuestas rápidas a posibles preguntas.

**En una frase:** reconoce por foto la denominación, el lado y la serie de un billete peruano con una red convolucional preentrenada (transfer learning).

## Datos clave

| | |
|---|---|
| **Problema** | Reconocer billetes de forma automática ayuda a personas con discapacidad visual, cajeros, casas de cambio y máquinas de cobro |
| **Dataset** | **Peruvian Banknotes** (Caytuiro-Silva, 2023, Mendeley Data): **9 053 imágenes** |
| **Clases** | **16** = 4 denominaciones (10, 20, 50, 100) × 2 lados (anverso, reverso) × 2 series (antigua, nueva) |
| **Técnica** | CNN **MobileNetV2** preentrenada en ImageNet + transfer learning en 2 fases |
| **Resultado** | **Accuracy 89.8 %** · macro F1 0.897 (372 imágenes de prueba) |
| **Salida** | Clase ganadora, top 5 de probabilidades y aviso de baja confianza (< 0.80) |

## Lo principal a mencionar

- No se entrena una red desde cero: se **reutiliza MobileNetV2**, que ya sabe reconocer bordes, texturas y formas.
- **Fase 1:** base congelada, solo se entrena la cabeza de 16 clases. **Fase 2:** fine-tuning de las últimas capas.
- El **aumento de datos** (giros, zoom, brillo, contraste) va dentro del modelo.
- Los errores se dan casi siempre **entre lados del mismo billete**, no entre denominaciones.
- Si la confianza es baja, el sistema **lo avisa** en vez de ocultarlo.

## Cómo funciona

1. La imagen se redimensiona a 224×224.
2. Se escala a [-1, 1], que es lo que espera MobileNetV2.
3. MobileNetV2 extrae características y la cabeza (Global Average Pooling, Dropout 0.3, Dense 16 softmax) clasifica.
4. Se devuelven las 5 clases más probables; el nombre de la clase se separa en denominación, lado y serie.

## Código para mostrar

**Base preentrenada + cabeza nueva** · `backend/scripts/entrenar_billetes.py:107-117`

```python
base = keras.applications.MobileNetV2(input_shape=(224, 224, 3), include_top=False,
                                      weights="imagenet")
base.trainable = False                              # fase 1: base congelada
x = layers.Rescaling(1 / 127.5, offset=-1)(x)       # [0,255] -> [-1,1]
x = base(x, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dropout(0.3)(x)
outputs = layers.Dense(num_classes, activation="softmax")(x)
```

*Qué resaltar:* `include_top=False` quita la clasificación original de ImageNet y se reemplaza por una de 16 clases.

**Fine-tuning** · `backend/scripts/entrenar_billetes.py:125`

```python
base.trainable = True
for i, layer in enumerate(base.layers):
    layer.trainable = i >= start and not isinstance(layer, layers.BatchNormalization)
```

*Qué resaltar:* solo se ajustan las capas finales y se dejan quietas las BatchNormalization para no desestabilizar el modelo.

**Del nombre de clase a la respuesta** · `backend/app/modules/image_classification/service.py:22` y `:133`

```python
CLASS_PATTERN = re.compile(r"^billete(\d+)_(anverso|reverso)_(antiguo|nuevo)$")
...
"low_confidence": best["probability"] < CONFIDENCE_THRESHOLD,   # 0.80
```

## Resultados

![Métricas y matriz de confusión](../../../../docs/img/03_metricas.jpg)

*Matriz de confusión en 372 imágenes de prueba: la diagonal concentra los aciertos.*

| Métrica | Valor |
|---|---|
| Accuracy | 89.8 % |
| Macro F1 | 0.897 |
| Imágenes de prueba | 372 |

![Pantalla de clasificación](../../../../docs/img/03_clasificar.jpg)

## Preguntas probables

- **¿Por qué transfer learning?** Con unas 9 000 imágenes no alcanza para entrenar una CNN desde cero; reutilizar ImageNet da buena precisión con pocos datos.
- **¿Por qué MobileNetV2?** Es liviana y rápida, corre en CPU y sirve para móviles.
- **¿Detecta billetes falsos?** No, solo reconoce denominación, lado y serie.
- **¿Cuándo falla?** Con fotos borrosas, reflejos o mucho fondo; por eso existe el aviso de baja confianza.

## Archivos del módulo

| Parte | Archivo |
|---|---|
| Entrenamiento | `backend/scripts/entrenar_billetes.py` |
| Inferencia | `backend/app/modules/image_classification/service.py` |
| Modelo y métricas | `backend/artifacts/image_classification/` |
| Pantalla | `frontend/src/modules/image-classification/index.tsx` |
