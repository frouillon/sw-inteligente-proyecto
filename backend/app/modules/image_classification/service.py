"""Servicio del módulo 03: carga del modelo MobileNetV2 y clasificación de billetes."""

import json
import logging
import re
from pathlib import Path

# service.py -> image_classification -> modules -> app -> backend
BACKEND_ROOT = Path(__file__).resolve().parents[3]
ARTIFACT_DIR = BACKEND_ROOT / "artifacts" / "image_classification"
MODEL_PATH = ARTIFACT_DIR / "CNN_transfer_learning_MobileNetV2.keras"
CLASS_NAMES_PATH = ARTIFACT_DIR / "class_names.json"
METRICS_PATH = ARTIFACT_DIR / "metrics.json"

IMG_SIZE = 224
NUM_CLASSES = 16
TOP_K = 5
# Umbral provisional: por debajo se avisa de baja confianza (no se rechaza la predicción).
CONFIDENCE_THRESHOLD = 0.80
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

CLASS_PATTERN = re.compile(r"^billete(\d+)_(anverso|reverso)_(antiguo|nuevo)$")
SERIES_LABELS = {"antiguo": "antigua", "nuevo": "nueva"}

logger = logging.getLogger(__name__)


def parse_class_name(class_name: str) -> dict:
    match = CLASS_PATTERN.match(class_name)
    if match is None:
        raise ValueError(f"Nombre de clase no reconocido: {class_name}")
    denomination, side, series = match.groups()
    return {
        "denomination": int(denomination),
        "side": side,
        "series": SERIES_LABELS[series],
    }


def preprocess_image(data: bytes):
    """Imagen RGB 0-255 (float32) de 224x224. La normalización va dentro del modelo."""
    import tensorflow as tf

    image = tf.io.decode_image(data, channels=3, expand_animations=False)
    return tf.image.resize(image, (IMG_SIZE, IMG_SIZE), method="bilinear")


class ImageClassificationService:
    def __init__(self) -> None:
        self.model = None
        self.classes: list[str] = []
        self.is_loaded = False

    def try_load_artifacts(self) -> None:
        self.model = None
        self.classes = []
        self.is_loaded = False
        if not MODEL_PATH.is_file() or not CLASS_NAMES_PATH.is_file():
            return
        try:
            import tensorflow as tf

            classes = json.loads(CLASS_NAMES_PATH.read_text(encoding="utf-8"))
            if len(classes) != NUM_CLASSES:
                raise ValueError(f"class_names.json debe tener {NUM_CLASSES} clases")
            for class_name in classes:
                parse_class_name(class_name)
            model = tf.keras.models.load_model(MODEL_PATH, compile=False)
            if model.output_shape[-1] != NUM_CLASSES:
                raise ValueError("la salida del modelo no coincide con las clases")
            self.model = model
            self.classes = classes
            self.is_loaded = True
        except Exception:
            logger.exception("No se pudo cargar el modelo de clasificación de billetes.")

    def load_metrics(self) -> dict | None:
        try:
            metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
            return {
                key: metrics[key]
                for key in (
                    "accuracy",
                    "macro_f1",
                    "confusion_matrix",
                    "classes",
                    "num_test_images",
                )
            }
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def status(self) -> dict:
        return {
            "model_loaded": self.is_loaded,
            "classes": self.classes,
            "metrics": self.load_metrics(),
            "confidence_threshold": CONFIDENCE_THRESHOLD,
        }

    def predict_probabilities(self, batch):
        # training=False mantiene desactivado el aumento de datos incluido en el modelo.
        return self.model(batch, training=False).numpy()

    def predict(self, data: bytes) -> dict:
        import tensorflow as tf

        try:
            image = preprocess_image(data)
        except tf.errors.OpError as exc:
            raise ValueError(
                "No se pudo leer la imagen. Comprueba que el archivo no esté dañado."
            ) from exc

        probabilities = self.predict_probabilities(image[tf.newaxis, ...])[0]
        ranking = probabilities.argsort()[::-1][:TOP_K]
        top = [
            {
                "class_name": self.classes[index],
                **parse_class_name(self.classes[index]),
                "probability": float(probabilities[index]),
            }
            for index in ranking
        ]
        best = top[0]
        return {
            "predicted_class": best["class_name"],
            "denomination": best["denomination"],
            "side": best["side"],
            "series": best["series"],
            "confidence": best["probability"],
            "top5": top,
            "low_confidence": best["probability"] < CONFIDENCE_THRESHOLD,
        }


image_classification_service = ImageClassificationService()
