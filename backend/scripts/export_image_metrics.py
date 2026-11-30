"""Calcula en test las métricas del modelo de billetes y guarda metrics.json.

Uso (desde backend/): python scripts/export_image_metrics.py [--dataset-dir RUTA]
"""

import argparse
import csv
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score  # noqa: E402

from app.modules.image_classification.service import (  # noqa: E402
    ARTIFACT_DIR,
    METRICS_PATH,
    NUM_CLASSES,
    image_classification_service,
    preprocess_image,
)

MODEL_NAME = "CNN transfer learning MobileNetV2"
EXPECTED_TEST_IMAGES = 372
TOLERANCE = 1e-6
BATCH_SIZE = 32
# Carpeta de artefactos externa, junto al repositorio.
DEFAULT_DATASET_DIR = BACKEND_ROOT.parents[1] / "artefactos" / "Peruvian Banknotes"


def read_csv(name: str) -> list[dict]:
    with (ARTIFACT_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    parser = argparse.ArgumentParser(description="Exporta las métricas de test del modelo.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    dataset_dir = parser.parse_args().dataset_dir

    import tensorflow as tf

    service = image_classification_service
    service.try_load_artifacts()
    if not service.is_loaded:
        print("ERROR: no se pudo cargar el modelo.")
        return 1

    rows = [row for row in read_csv("particiones.csv") if row["split"] == "test"]
    if len(rows) != EXPECTED_TEST_IMAGES:
        print(f"ERROR: hay {len(rows)} imágenes de test; se esperaban {EXPECTED_TEST_IMAGES}.")
        return 1
    missing = [row["ruta"] for row in rows if not (dataset_dir / row["ruta"]).is_file()]
    if missing:
        print(f"ERROR: faltan {len(missing)} imágenes en {dataset_dir}, p. ej. {missing[0]}")
        return 1

    y_true = [service.classes.index(row["clase"]) for row in rows]
    y_pred: list[int] = []
    for start in range(0, len(rows), BATCH_SIZE):
        batch = tf.stack(
            [
                preprocess_image((dataset_dir / row["ruta"]).read_bytes())
                for row in rows[start : start + BATCH_SIZE]
            ]
        )
        y_pred.extend(int(i) for i in service.predict_probabilities(batch).argmax(axis=1))

    labels = list(range(NUM_CLASSES))
    accuracy = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))

    reference = next(
        row for row in read_csv("resultados_comparacion.csv") if row["modelo"] == MODEL_NAME
    )
    expected_accuracy = float(reference["test_accuracy"])
    print(f"Imágenes de test: {len(rows)}")
    print(f"Accuracy: {accuracy:.16f} (referencia {expected_accuracy:.16f})")
    print(f"Macro-F1: {macro_f1:.16f} (referencia {float(reference['test_macro_f1']):.16f})")

    if abs(accuracy - expected_accuracy) > TOLERANCE:
        print("ERROR: el accuracy no coincide con la referencia; no se escribe metrics.json.")
        return 1

    payload = {
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "classes": service.classes,
        "num_test_images": len(rows),
    }
    METRICS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Guardado: {METRICS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
