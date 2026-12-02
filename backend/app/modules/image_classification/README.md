# 03 · Clasificación de billetes peruanos (MobileNetV2)

> Guía para exponer el módulo en unos 5 minutos. Elige las partes que quieras contar; el orden sugerido está al final.

![Módulo 03](../../../../docs/img/03_clasificar.jpg)

## 1. El problema (30 s)

Reconocer billetes de forma automática ayuda a personas con discapacidad visual, a cajeros y a máquinas de cobro. El módulo identifica la **denominación** (10, 20, 50, 100), el **lado** (anverso o reverso) y la **serie** (antigua o nueva) a partir de una foto.

## 2. Las clases (30 s)

4 denominaciones × 2 lados × 2 series = **16 clases**. El nombre de cada clase ya trae la información:

```python
# service.py
CLASS_PATTERN = re.compile(r"^billete(\d+)_(anverso|reverso)_(antiguo|nuevo)$")
# "billete50_reverso_nuevo" -> {denomination: 50, side: "reverso", series: "nueva"}
```

## 3. El modelo: transfer learning (1 min 30 s)

En vez de entrenar una CNN desde cero (harían falta miles de fotos), se reutiliza **MobileNetV2 preentrenada en ImageNet** y solo se entrena una cabeza nueva.

```python
# backend/scripts/entrenar_billetes.py
base = keras.applications.MobileNetV2(input_shape=(224, 224, 3), include_top=False, weights="imagenet")
base.trainable = False                                  # fase 1: base congelada
x = layers.Rescaling(1 / 127.5, offset=-1)(x)           # [0,255] -> [-1,1], lo que espera MobileNetV2
...
outputs = layers.Dense(num_classes, activation="softmax")(x)
```

- **Fase 1:** solo entrena la cabeza (GlobalAveragePooling, Dropout 0.3, Dense 16).
- **Fase 2 (fine-tuning):** se descongelan las últimas capas de la base, excepto BatchNormalization.
- **Aumento de datos** dentro del modelo: giros, zoom, brillo y contraste. En inferencia se apaga con `training=False`.

## 4. Métricas (45 s)

| Métrica | Valor |
|---|---|
| Accuracy (test) | **89.8 %** |
| Macro F1 | 0.897 |
| Imágenes de prueba | 372 |

La pantalla muestra la **matriz de confusión**: los errores típicos son entre lados del mismo billete, no entre denominaciones.

## 5. Demo (1 min)

1. Subir la foto de un billete y mostrar el top 5 de probabilidades.
2. Subir una foto borrosa o de lado: aparece el aviso de **baja confianza** (umbral 0.80).

```python
# service.py
"low_confidence": best["probability"] < CONFIDENCE_THRESHOLD,
```

## 6. Limitaciones

- Solo billetes peruanos de 10 a 100 soles; no detecta falsificaciones.
- Fotos con mucho fondo o reflejos bajan la confianza.

## Archivos

| Capa | Archivo |
|---|---|
| Entrenamiento | `backend/scripts/entrenar_billetes.py` |
| Inferencia | `backend/app/modules/image_classification/service.py` |
| Artefactos | `backend/artifacts/image_classification/` (modelo `.keras`, clases, métricas) |
| Pantalla | `frontend/src/modules/image-classification/index.tsx` |

## Guion sugerido de 5 min

| Tiempo | Qué decir |
|---|---|
| 0:00 a 0:30 | Problema |
| 0:30 a 1:00 | Las 16 clases |
| 1:00 a 2:30 | Transfer learning en 2 fases |
| 2:30 a 3:15 | Métricas y matriz de confusión |
| 3:15 a 4:30 | Demo con una foto buena y una mala |
| 4:30 a 5:00 | Limitaciones y cierre |
