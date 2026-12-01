"""Entrena el clasificador de billetes peruanos del módulo 03 (MobileNetV2, transfer learning).

Reconstruye el entrenamiento del modelo que está en artifacts/image_classification/: misma
arquitectura (leída del .keras guardado), mismas particiones (particiones.csv) y mismo
preprocesamiento. Los pesos finales pueden variar ligeramente por la aleatoriedad del aumento de
datos y del orden de los lotes.

Dataset: "Peruvian Banknotes" (Caytuiro-Silva, 2023), Mendeley Data,
DOI 10.17632/22jmt8xhpn.1 — https://data.mendeley.com/datasets/22jmt8xhpn/1
Descomprímelo de modo que la carpeta contenga training_set/ y validation_set/.

Particiones (particiones.csv):
  - train = training_set completo (6 568 imágenes)
  - val y test = validation_set dividido de forma estratificada (2 113 / 372)
  El testing_set original del dataset no se usa porque no trae etiquetas por carpeta.

Arquitectura:
  entrada RGB 224x224 (0-255) -> aumento de datos (rotación ±10°, traslación 5 %, zoom 10 %,
  brillo ±20 %, contraste 20 %) -> Rescaling a [-1, 1] -> MobileNetV2 (ImageNet, sin cabeza)
  -> GlobalAveragePooling -> Dropout 0.3 -> Dense 16 softmax.

Entrenamiento en dos fases (pesos de clase balanceados, el dataset está desbalanceado):
  1. Extracción de características: base congelada, Adam 1e-3.
  2. Ajuste fino: se descongelan los bloques 14-16 de MobileNetV2 (BatchNorm congelado),
     Adam 1e-4 con ReduceLROnPlateau (×0.5).

Uso (desde backend/):
  python scripts/entrenar_billetes.py --dataset-dir "RUTA/Peruvian Banknotes"
  python scripts/entrenar_billetes.py --dataset-dir RUTA --epocas-base 3 --epocas-fino 3  # prueba rápida
Después: python scripts/export_image_metrics.py --dataset-dir RUTA  (recalcula metrics.json)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = BACKEND_ROOT / "artifacts" / "image_classification"
PARTITIONS_PATH = ARTIFACT_DIR / "particiones.csv"
CLASS_NAMES_PATH = ARTIFACT_DIR / "class_names.json"
MODEL_NAME = "CNN_transfer_learning_MobileNetV2.keras"

IMG_SIZE = 224
BATCH_SIZE = 32
SEED = 42
FINE_TUNE_FROM = "block_14_expand"  # primera capa que se descongela en la fase 2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset-dir", type=Path, required=True,
                        help="Carpeta que contiene training_set/ y validation_set/.")
    parser.add_argument("--salida", type=Path, default=ARTIFACT_DIR,
                        help="Carpeta donde se guarda el modelo (por defecto, la de artefactos).")
    parser.add_argument("--epocas-base", type=int, default=15)
    parser.add_argument("--epocas-fino", type=int, default=30)
    parser.add_argument("--paciencia", type=int, default=6)
    return parser.parse_args()


def load_partitions(dataset_dir: Path):
    import pandas as pd

    parts = pd.read_csv(PARTITIONS_PATH)
    parts["ruta_abs"] = parts["ruta"].map(lambda r: str(dataset_dir / r))
    missing = [p for p in parts["ruta_abs"] if not Path(p).is_file()]
    if missing:
        sys.exit(f"Faltan {len(missing)} imágenes del dataset (p. ej. {missing[0]}). Revisa --dataset-dir.")
    return parts


def make_dataset(frame, training: bool):
    import tensorflow as tf

    def load(path, label):
        data = tf.io.read_file(path)
        image = tf.image.decode_image(data, channels=3, expand_animations=False)
        # Igual que en la API: float32 0-255 y resize bilineal; la normalización va dentro del modelo.
        image = tf.image.resize(tf.cast(image, tf.float32), (IMG_SIZE, IMG_SIZE))
        return image, label

    ds = tf.data.Dataset.from_tensor_slices((frame["ruta_abs"].tolist(), frame["y"].astype("int32").tolist()))
    if training:
        ds = ds.shuffle(len(frame), seed=SEED, reshuffle_each_iteration=True)
    return ds.map(load, num_parallel_calls=tf.data.AUTOTUNE).batch(BATCH_SIZE).prefetch(tf.data.AUTOTUNE)


def build_model(num_classes: int):
    import tensorflow as tf
    from tensorflow import keras
    from tensorflow.keras import layers

    augmentation = keras.Sequential(
        [
            layers.RandomRotation(10 / 360, fill_mode="nearest"),
            layers.RandomTranslation(0.05, 0.05, fill_mode="nearest"),
            layers.RandomZoom(0.1, fill_mode="nearest"),
            layers.RandomBrightness(0.2, value_range=(0, 255)),
            layers.RandomContrast(0.2, value_range=(0, 255)),
        ],
        name="aumento_datos",
    )
    base = keras.applications.MobileNetV2(input_shape=(IMG_SIZE, IMG_SIZE, 3), include_top=False,
                                          weights="imagenet", name="base")
    base.trainable = False

    inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
    x = augmentation(inputs)
    x = layers.Rescaling(1 / 127.5, offset=-1)(x)  # [0,255] -> [-1,1], lo que espera MobileNetV2
    x = base(x, training=False)  # BatchNorm siempre en modo inferencia
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(num_classes, activation="softmax")(x)
    tf.random.set_seed(SEED)
    return keras.Model(inputs, outputs), base


def unfreeze_top(base) -> int:
    from tensorflow.keras import layers

    base.trainable = True
    start = next(i for i, layer in enumerate(base.layers) if layer.name == FINE_TUNE_FROM)
    for i, layer in enumerate(base.layers):
        layer.trainable = i >= start and not isinstance(layer, layers.BatchNormalization)
    return sum(1 for layer in base.layers if layer.trainable)


def main() -> None:
    args = parse_args()
    import numpy as np
    from sklearn.utils.class_weight import compute_class_weight
    from tensorflow import keras

    class_names = json.loads(CLASS_NAMES_PATH.read_text(encoding="utf-8"))
    parts = load_partitions(args.dataset_dir)
    train, val = parts[parts["split"] == "train"], parts[parts["split"] == "val"]
    print(f"train={len(train)}  val={len(val)}  test={int((parts['split'] == 'test').sum())}")

    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=train["y"].to_numpy())
    class_weight = {i: float(w) for i, w in enumerate(weights)}
    train_ds, val_ds = make_dataset(train, True), make_dataset(val, False)

    model, base = build_model(len(class_names))
    early = keras.callbacks.EarlyStopping(monitor="val_loss", patience=args.paciencia, restore_best_weights=True)
    t0 = time.time()

    print("\n== Fase 1: base congelada ==")
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    model.fit(train_ds, validation_data=val_ds, epochs=args.epocas_base, class_weight=class_weight, callbacks=[early])

    print(f"\n== Fase 2: ajuste fino desde {FINE_TUNE_FROM} ({unfreeze_top(base)} capas entrenables) ==")
    model.compile(optimizer=keras.optimizers.Adam(1e-4), loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    reduce = keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2, min_lr=1e-6)
    model.fit(train_ds, validation_data=val_ds, epochs=args.epocas_fino, class_weight=class_weight,
              callbacks=[early, reduce])

    args.salida.mkdir(parents=True, exist_ok=True)
    destino = args.salida / MODEL_NAME
    model.save(destino)
    loss, acc = model.evaluate(val_ds, verbose=0)
    print(f"\nModelo guardado en {destino}  ({time.time() - t0:.0f} s)  val_accuracy={acc:.4f}")
    print("Siguiente paso: python scripts/export_image_metrics.py --dataset-dir", args.dataset_dir)


if __name__ == "__main__":
    main()
