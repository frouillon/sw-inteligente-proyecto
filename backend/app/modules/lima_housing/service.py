"""Entrenamiento, persistencia y tasación de inmuebles en Lima Metropolitana."""

from __future__ import annotations

import io
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

# service.py -> lima_housing -> modules -> app -> backend
BACKEND_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = BACKEND_ROOT / "data" / "lima_housing"
ARTIFACT_DIR = BACKEND_ROOT / "artifacts" / "lima_housing"
MODEL_PATH = ARTIFACT_DIR / "model.joblib"
META_PATH = ARTIFACT_DIR / "metadata.json"

PEN_PER_USD = 3.75
PEN_PRICE_MEDIAN_THRESHOLD = 1_500_000

CLEAN_COLUMNS = [
    "price_usd",
    "district",
    "property_type",
    "area_m2",
    "bedrooms",
    "bathrooms",
    "parking",
    "age_years",
]
FEATURE_COLUMNS = [
    "district",
    "property_type",
    "area_m2",
    "bedrooms",
    "bathrooms",
    "parking",
    "age_years",
]
CATEGORICAL_FEATURES = ["district", "property_type"]
NUMERIC_FEATURES = ["area_m2", "bedrooms", "bathrooms", "parking", "age_years"]

DISPLAY_NAMES = {
    "district": "Distrito",
    "property_type": "Tipo de inmueble",
    "area_m2": "Área (m²)",
    "bedrooms": "Dormitorios",
    "bathrooms": "Baños",
    "parking": "Cocheras",
    "age_years": "Antigüedad",
}

COLUMN_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "price_usd",
        ("precio de venta", "precio", "price", "valor comercial", "valor", "costo", "cost"),
    ),
    (
        "district",
        ("distrito", "district", "ubicacion", "zona", "barrio", "neighborhood"),
    ),
    (
        "property_type",
        (
            "tipo de inmueble",
            "tipo de propiedad",
            "property type",
            "property_type",
            "categoria",
            "tipo",
        ),
    ),
    (
        "area_m2",
        ("area construida", "area total", "superficie", "metros cuadrados", "area", "m2"),
    ),
    (
        "bedrooms",
        ("dormitorios", "dormitorio", "bedrooms", "bedroom", "habitaciones", "habitacion"),
    ),
    ("bathrooms", ("banos", "bano", "bathrooms", "bathroom")),
    (
        "parking",
        ("estacionamientos", "estacionamiento", "cocheras", "cochera", "parking", "garage", "garaje"),
    ),
    ("age_years", ("antiguedad", "anos de antiguedad", "age", "anos", "edad")),
)

DISTRICT_USD_PER_M2: dict[str, float] = {
    "SAN ISIDRO": 3200,
    "MIRAFLORES": 2900,
    "BARRANCO": 2500,
    "SANTIAGO DE SURCO": 2100,
    "SAN BORJA": 2150,
    "LA MOLINA": 1900,
    "MAGDALENA DEL MAR": 1850,
    "SURQUILLO": 1750,
    "JESÚS MARÍA": 1700,
    "LINCE": 1650,
    "PUEBLO LIBRE": 1600,
    "SAN MIGUEL": 1500,
    "CHORRILLOS": 1300,
    "BREÑA": 1250,
    "CERCADO DE LIMA": 1100,
    "RÍMAC": 980,
    "LOS OLIVOS": 920,
    "SAN MARTÍN DE PORRES": 800,
    "INDEPENDENCIA": 740,
    "COMAS": 700,
}
PROPERTY_TYPES = ("DEPARTAMENTO", "CASA", "DUPLEX")
PROPERTY_TYPE_PROBABILITIES = (0.70, 0.22, 0.08)
TYPE_FACTOR = {"DEPARTAMENTO": 1.0, "CASA": 0.82, "DUPLEX": 1.10}
ROWS_PER_DISTRICT = 40


def fold(value: object) -> str:
    text = str(value).strip().casefold()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return text.replace("²", "2").replace("º", "").replace("°", "")


def parse_grouped_number(text: str) -> float:
    cleaned = text.strip()
    if cleaned in {"", "-", ".", ",", "-.", "-,", "+", "+.", "+,"}:
        return math.nan
    negative = cleaned.startswith("-")
    cleaned = cleaned[1:] if negative else cleaned
    cleaned = cleaned.rstrip(".,")
    if not cleaned:
        return math.nan
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif cleaned.count(",") > 1:
        parts = cleaned.split(",")
        if all(len(part) == 3 for part in parts[1:]):
            cleaned = "".join(parts)
        else:
            return math.nan
    elif cleaned.count(".") > 1:
        parts = cleaned.split(".")
        if all(len(part) == 3 for part in parts[1:]):
            cleaned = "".join(parts)
        else:
            return math.nan
    elif "," in cleaned:
        left, right = cleaned.split(",", 1)
        cleaned = f"{left}{right}" if len(right) == 3 else f"{left}.{right}"
    elif "." in cleaned:
        left, right = cleaned.split(".", 1)
        if len(right) == 3 and left != "":
            cleaned = f"{left}{right}"
    try:
        number = float(cleaned)
    except ValueError:
        return math.nan
    if not math.isfinite(number):
        return math.nan
    return -number if negative else number


def parse_price(value: object) -> float:
    if isinstance(value, bool) or value is None:
        return math.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else math.nan
    text = fold(value)
    if not text or text in {"nan", "none", "null"}:
        return math.nan
    for token in ("s/.", "s/", "us$", "usd", "pen", "soles", "dolares", "$"):
        text = text.replace(token, "")
    text = re.sub(r"[^0-9,.\-]", "", text)
    return parse_grouped_number(text)


def parse_loose_number(value: object) -> float:
    if isinstance(value, bool) or value is None:
        return math.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else math.nan
    text = str(value).strip()
    if not text or fold(text) in {"nan", "none", "null"}:
        return math.nan
    match = re.search(r"-?\d[\d.,]*", text.replace(" ", ""))
    if not match:
        return math.nan
    return parse_grouped_number(match.group(0))


def parse_age(value: object) -> float:
    if isinstance(value, bool) or value is None:
        return math.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else math.nan
    text = fold(value)
    if not text or text in {"nan", "none", "null"}:
        return math.nan
    if any(token in text for token in ("estrenar", "nuevo", "nueva", "brand new")):
        return 0.0
    return parse_loose_number(value)


def clean_label(value: object) -> str:
    if value is None or isinstance(value, bool):
        return ""
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    text = " ".join(str(value).strip().split())
    if not text or fold(text) in {"nan", "none", "null", "nat"}:
        return ""
    return text.upper()


def keyword_hit(name: str, keyword: str) -> bool:
    needle = fold(keyword)
    if not needle:
        return False
    if " " in needle or "_" in needle or len(needle) >= 8:
        return needle in name
    pattern = rf"(?:^|[^a-z0-9]){re.escape(needle)}[a-z0-9]*"
    return re.search(pattern, name) is not None


def detect_columns(columns: list[object]) -> dict[str, int]:
    candidates: list[tuple[int, str, int]] = []
    for index, column in enumerate(columns):
        name = fold(column)
        compact = re.sub(r"[^a-z0-9]+", " ", name).strip()
        for target, keywords in COLUMN_KEYWORDS:
            best = 0
            for keyword in keywords:
                if not keyword_hit(name, keyword):
                    continue
                needle = fold(keyword)
                score = len(needle) * 10
                if compact == needle:
                    score += 800
                best = max(best, score)
            if best:
                candidates.append((best, target, index))
    candidates.sort(key=lambda item: item[0], reverse=True)
    assigned: dict[str, int] = {}
    used: set[int] = set()
    for _score, target, index in candidates:
        if target in assigned or index in used:
            continue
        assigned[target] = index
        used.add(index)
    return assigned


def empty_frame() -> pd.DataFrame:
    return pd.DataFrame(columns=CLEAN_COLUMNS)


def normalize_frame(raw: pd.DataFrame) -> pd.DataFrame:
    if raw is None or raw.empty:
        return empty_frame()
    mapping = detect_columns(list(raw.columns))
    if any(key not in mapping for key in ("price_usd", "district", "area_m2")):
        return empty_frame()

    prices = pd.to_numeric(raw.iloc[:, mapping["price_usd"]].map(parse_price), errors="coerce")
    positive = prices[prices > 0]
    if not positive.empty and float(positive.median()) > PEN_PRICE_MEDIAN_THRESHOLD:
        prices = prices / PEN_PER_USD

    frame = pd.DataFrame(index=raw.index)
    frame["price_usd"] = prices
    frame["district"] = raw.iloc[:, mapping["district"]].map(clean_label)
    if "property_type" in mapping:
        frame["property_type"] = raw.iloc[:, mapping["property_type"]].map(clean_label)
    else:
        frame["property_type"] = "DEPARTAMENTO"
    frame.loc[frame["property_type"].eq("") | frame["property_type"].isna(), "property_type"] = "DEPARTAMENTO"
    frame["area_m2"] = raw.iloc[:, mapping["area_m2"]].map(parse_loose_number)
    if "bedrooms" in mapping:
        frame["bedrooms"] = raw.iloc[:, mapping["bedrooms"]].map(parse_loose_number)
    else:
        frame["bedrooms"] = np.nan
    if "bathrooms" in mapping:
        frame["bathrooms"] = raw.iloc[:, mapping["bathrooms"]].map(parse_loose_number)
    else:
        frame["bathrooms"] = np.nan
    if "parking" in mapping:
        frame["parking"] = raw.iloc[:, mapping["parking"]].map(parse_loose_number)
    else:
        frame["parking"] = 0.0
    frame["parking"] = pd.to_numeric(frame["parking"], errors="coerce").fillna(0.0)
    if "age_years" in mapping:
        frame["age_years"] = raw.iloc[:, mapping["age_years"]].map(parse_age)
    else:
        frame["age_years"] = np.nan

    defaults = {"bedrooms": 2.0, "bathrooms": 1.0, "age_years": 10.0}
    for column, default in defaults.items():
        numeric = pd.to_numeric(frame[column], errors="coerce")
        if int(numeric.notna().sum()) == 0:
            frame[column] = default
        else:
            frame[column] = numeric

    frame["area_m2"] = pd.to_numeric(frame["area_m2"], errors="coerce")
    frame["price_usd"] = pd.to_numeric(frame["price_usd"], errors="coerce")
    mask = frame["price_usd"].gt(0) & frame["area_m2"].gt(0) & frame["district"].ne("")
    clean = frame.loc[mask, CLEAN_COLUMNS].copy()
    clean["district"] = clean["district"].astype(str)
    clean["property_type"] = clean["property_type"].astype(str)
    return clean.reset_index(drop=True)


def read_csv_flexible(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = path.read_text(encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
        sample = text[:8192]
        counts = {",": sample.count(","), ";": sample.count(";"), "\t": sample.count("\t")}
        separator = max(counts, key=lambda item: counts[item])
        if counts[separator] == 0:
            separator = ","
        return pd.read_csv(io.StringIO(text), sep=separator)
    if last_error:
        raise last_error
    raise ValueError(f"No se pudo leer {path.name}")


def sample_area(property_type: str, rng: np.random.Generator) -> float:
    if property_type == "CASA":
        return float(rng.integers(130, 381))
    if property_type == "DUPLEX":
        return float(rng.integers(75, 211))
    return float(rng.integers(40, 176))


def sample_bedrooms(area_m2: float, rng: np.random.Generator) -> int:
    estimate = int(round(area_m2 / 38))
    jitter = int(rng.integers(-1, 2))
    return int(min(6, max(1, estimate + jitter)))


def sample_bathrooms(bedrooms: int, rng: np.random.Generator) -> int:
    discount = int(rng.integers(0, 2))
    return int(min(5, max(1, bedrooms - discount)))


def sample_parking(base_ppm2: float, rng: np.random.Generator) -> int:
    if base_ppm2 >= 2000:
        options = [1, 1, 2, 2, 2, 3]
    elif base_ppm2 >= 1300:
        options = [0, 1, 1, 1, 2]
    else:
        options = [0, 0, 0, 1, 1]
    return int(rng.choice(np.array(options, dtype=int)))


def build_fallback_frame() -> pd.DataFrame:
    """Muestra sintética de Lima Metropolitana, reproducible, en USD.

    Se usa solo cuando backend/data/lima_housing/ no tiene un CSV real (ver el README de esa
    carpeta). Los precios base por m² de DISTRICT_USD_PER_M2 son referencias aproximadas del
    mercado de departamentos de Lima; el resto (tipo, antigüedad, dormitorios, cocheras, ruido)
    son supuestos del generador. Las métricas obtenidas con esta muestra NO miden el desempeño
    del modelo sobre el mercado real.
    """
    rng = np.random.default_rng(42)
    records: list[dict[str, object]] = []
    for district, base_ppm2 in DISTRICT_USD_PER_M2.items():
        for _ in range(ROWS_PER_DISTRICT):
            property_type = str(rng.choice(list(PROPERTY_TYPES), p=PROPERTY_TYPE_PROBABILITIES))
            area_m2 = sample_area(property_type, rng)
            bedrooms = sample_bedrooms(area_m2, rng)
            bathrooms = sample_bathrooms(bedrooms, rng)
            parking = sample_parking(base_ppm2, rng)
            age_years = int(rng.integers(0, 41))
            age_factor = max(0.55, 1 - 0.006 * age_years)
            shock = 1.0
            if float(rng.random()) < 0.30:
                shock *= float(rng.choice(np.array([0.92, 1.08])))
            if float(rng.random()) < 0.15:
                shock *= float(rng.choice(np.array([0.88, 1.12])))
            noise = float(rng.lognormal(0.0, 0.09))
            price = (
                base_ppm2
                * area_m2
                * TYPE_FACTOR[property_type]
                * age_factor
                * (1 + 0.02 * (bedrooms - 2))
                * (1 + 0.03 * (bathrooms - 1))
                * (1 + 0.02 * parking)
                * shock
                * noise
            )
            records.append(
                {
                    "price_usd": float(max(18000, round(price))),
                    "district": district,
                    "property_type": property_type,
                    "area_m2": area_m2,
                    "bedrooms": bedrooms,
                    "bathrooms": bathrooms,
                    "parking": parking,
                    "age_years": age_years,
                }
            )
    frame = pd.DataFrame.from_records(records, columns=CLEAN_COLUMNS)
    return frame.sample(frac=1.0, random_state=42).reset_index(drop=True)


def load_dataset() -> tuple[pd.DataFrame, int, str]:
    if DATA_DIR.is_dir():
        csvs = sorted(
            (path for path in DATA_DIR.iterdir() if path.is_file() and path.suffix.lower() == ".csv"),
            key=lambda path: path.name.casefold(),
        )
        if csvs:
            try:
                raw = read_csv_flexible(csvs[0])
                clean = normalize_frame(raw)
                if not clean.empty:
                    return clean, int(len(raw)), f"csv:{csvs[0].name}"
            except Exception:
                pass
    fallback = build_fallback_frame()
    return fallback, int(len(fallback)), "fallback"


def sort_labels(values: list[object]) -> list[str]:
    cleaned = {str(value).strip() for value in values if str(value).strip()}
    return sorted(cleaned, key=fold)


def make_one_hot() -> OneHotEncoder:
    try:
        return OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    except TypeError:
        return OneHotEncoder(handle_unknown="ignore", sparse=False)


def map_feature(generated_name: str) -> str | None:
    raw = generated_name.split("__", 1)[-1]
    if raw in DISPLAY_NAMES:
        return raw
    for key in ("property_type", "age_years", "area_m2", "bedrooms", "bathrooms", "parking", "district"):
        if raw.startswith(f"{key}_"):
            return key
    return None


def feature_importance(pipeline: Pipeline) -> list[dict[str, float | str]]:
    names = list(pipeline.named_steps["prep"].get_feature_names_out())
    values = pipeline.named_steps["regressor"].feature_importances_
    if len(names) != len(values):
        raise ValueError("No se pudo alinear la importancia de variables con las columnas.")
    grouped = {key: 0.0 for key in DISPLAY_NAMES}
    for name, importance in zip(names, values, strict=True):
        key = map_feature(str(name))
        if key is None:
            continue
        grouped[key] += float(importance)
    ordered = sorted(grouped.items(), key=lambda item: item[1], reverse=True)
    return [{"name": DISPLAY_NAMES[key], "importance": float(score)} for key, score in ordered]


def json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return None
        return number
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    return value


def build_pipeline(n_estimators: int) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", make_one_hot(), CATEGORICAL_FEATURES),
            (
                "num",
                Pipeline(steps=[("imputer", SimpleImputer(strategy="median"))]),
                NUMERIC_FEATURES,
            ),
        ]
    )
    regressor = RandomForestRegressor(
        n_estimators=n_estimators,
        random_state=42,
        n_jobs=-1,
    )
    return Pipeline(steps=[("prep", preprocessor), ("regressor", regressor)])


class LimaHousingService:
    def __init__(self) -> None:
        self.model: Pipeline | None = None
        self.metadata: dict | None = None
        self.is_trained = False
        self.df, self.rows_raw, self.data_origin = load_dataset()

    def try_load_artifacts(self) -> None:
        if not MODEL_PATH.is_file() or not META_PATH.is_file():
            self.model = None
            self.metadata = None
            self.is_trained = False
            return
        try:
            model = joblib.load(MODEL_PATH)
            metadata = json.loads(META_PATH.read_text(encoding="utf-8"))
            if not isinstance(metadata, dict) or not isinstance(metadata.get("training_report"), dict):
                raise ValueError("metadata incompleta")
            self.model = model
            self.metadata = metadata
            self.is_trained = True
        except Exception:
            self.model = None
            self.metadata = None
            self.is_trained = False

    def _labels(self, column: str) -> list[str]:
        if self.df is None or self.df.empty or column not in self.df.columns:
            return []
        return sort_labels(self.df[column].tolist())

    def _dataset_stats(self) -> dict[str, float | int]:
        if self.df is None or self.df.empty:
            return {
                "rows_raw": int(self.rows_raw),
                "rows_clean": 0,
                "n_districts": 0,
                "n_property_types": 0,
                "median_price_usd": 0.0,
                "data_origin": self.data_origin,
            }
        return {
            "rows_raw": int(self.rows_raw),
            "rows_clean": int(len(self.df)),
            "n_districts": int(self.df["district"].nunique()),
            "n_property_types": int(self.df["property_type"].nunique()),
            "median_price_usd": round(float(self.df["price_usd"].median()), 2),
            "data_origin": self.data_origin,
        }

    def status(self) -> dict:
        stats = self._dataset_stats()
        if self.is_trained and isinstance(self.metadata, dict):
            districts = self.metadata.get("districts") or self._labels("district")
            property_types = self.metadata.get("property_types") or self._labels("property_type")
            return {
                "is_trained": True,
                "trained_at": self.metadata.get("trained_at"),
                "districts": list(districts),
                "property_types": list(property_types),
                "dataset_stats": stats,
                "training_report": self.metadata.get("training_report"),
            }
        return {
            "is_trained": False,
            "trained_at": None,
            "districts": self._labels("district"),
            "property_types": self._labels("property_type"),
            "dataset_stats": stats,
            "training_report": None,
        }

    def train(self, n_estimators: int, test_size: float) -> dict:
        self.df, self.rows_raw, self.data_origin = load_dataset()
        df = self.df
        if len(df) < 30:
            raise ValueError("No hay suficientes registros limpios para entrenar (mínimo 30).")

        features = df.loc[:, FEATURE_COLUMNS].copy()
        features["district"] = features["district"].astype(str)
        features["property_type"] = features["property_type"].astype(str)
        for column in NUMERIC_FEATURES:
            features[column] = pd.to_numeric(features[column], errors="coerce")
        target_usd = pd.to_numeric(df["price_usd"], errors="coerce").to_numpy(dtype=float)
        valid = np.isfinite(target_usd) & (target_usd > 0)
        features = features.loc[valid].reset_index(drop=True)
        target_usd = target_usd[valid]
        if len(features) < 30:
            raise ValueError("No hay suficientes registros limpios para entrenar (mínimo 30).")

        y = np.log1p(target_usd)
        x_train, x_test, y_train, y_test = train_test_split(
            features,
            y,
            test_size=test_size,
            random_state=42,
        )
        pipeline = build_pipeline(n_estimators)
        started = time.perf_counter()
        pipeline.fit(x_train, y_train)
        training_time_sec = time.perf_counter() - started

        y_true_usd = np.expm1(y_test)
        y_pred_usd = np.maximum(np.expm1(pipeline.predict(x_test)), 0.0)
        r2 = float(r2_score(y_true_usd, y_pred_usd))
        mae = float(mean_absolute_error(y_true_usd, y_pred_usd))
        rmse = float(math.sqrt(mean_squared_error(y_true_usd, y_pred_usd)))
        mask = y_true_usd > 0
        if bool(np.any(mask)):
            mape = float(np.mean(np.abs((y_true_usd[mask] - y_pred_usd[mask]) / y_true_usd[mask])) * 100)
        else:
            mape = 0.0

        ppm2 = df["price_usd"].astype(float) / df["area_m2"].astype(float)
        district_median = {
            str(district): round(float(value), 2)
            for district, value in ppm2.groupby(df["district"]).median().items()
        }
        global_median = round(float(ppm2.median()), 2)
        districts = sort_labels(df["district"].tolist())
        property_types = sort_labels(df["property_type"].tolist())
        stats = self._dataset_stats()
        report = {
            "r2": r2,
            "mae_usd": round(mae, 2),
            "rmse_usd": round(rmse, 2),
            "mape_pct": round(mape, 4),
            "training_time_sec": round(float(training_time_sec), 4),
            "feature_importance": feature_importance(pipeline),
            "n_estimators": int(n_estimators),
            "test_size": float(test_size),
            "rows_train": int(len(x_train)),
            "rows_test": int(len(x_test)),
        }
        metadata = {
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "n_estimators": int(n_estimators),
            "test_size": float(test_size),
            "districts": districts,
            "property_types": property_types,
            "dataset_stats": stats,
            "training_report": report,
            "district_median_price_m2": district_median,
            "global_median_price_m2": global_median,
            "mae_usd": report["mae_usd"],
        }
        payload = json_safe(metadata)
        if not isinstance(payload, dict):
            raise ValueError("No se pudo serializar la metadata del entrenamiento.")

        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipeline, MODEL_PATH)
        META_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.model = pipeline
        self.metadata = payload
        self.is_trained = True
        return self.status()

    def _median_for(self, district: str) -> float:
        if not isinstance(self.metadata, dict):
            return 0.0
        table = self.metadata.get("district_median_price_m2") or {}
        raw_value = table.get(district)
        if raw_value is None:
            raw_value = self.metadata.get("global_median_price_m2")
        try:
            number = float(raw_value)
        except (TypeError, ValueError):
            number = 0.0
        if math.isfinite(number) and number > 0:
            return number
        try:
            fallback = float(self.metadata.get("global_median_price_m2"))
        except (TypeError, ValueError):
            return 0.0
        if math.isfinite(fallback) and fallback > 0:
            return fallback
        return 0.0

    def predict(
        self,
        *,
        district: str,
        property_type: str,
        area_m2: float,
        bedrooms: float,
        bathrooms: float,
        parking: float,
        age_years: float,
    ) -> dict:
        if not self.is_trained or self.model is None or not isinstance(self.metadata, dict):
            raise ValueError("El modelo aún no está entrenado.")
        district = " ".join(district.strip().split()).upper()
        property_type = " ".join(property_type.strip().split()).upper()
        row = pd.DataFrame(
            [
                {
                    "district": district,
                    "property_type": property_type,
                    "area_m2": float(area_m2),
                    "bedrooms": float(bedrooms),
                    "bathrooms": float(bathrooms),
                    "parking": float(parking),
                    "age_years": float(age_years),
                }
            ],
            columns=FEATURE_COLUMNS,
        )
        raw_log = float(self.model.predict(row)[0])
        prediction_usd = max(0.0, float(np.expm1(raw_log)))
        price_per_m2 = prediction_usd / float(area_m2) if area_m2 else 0.0
        median = self._median_for(district)
        if median > 0:
            delta = ((price_per_m2 - median) / median) * 100
        else:
            delta = 0.0
        report = self.metadata.get("training_report") or {}
        try:
            mae = float(report.get("mae_usd") or self.metadata.get("mae_usd") or 0.0)
        except (TypeError, ValueError):
            mae = 0.0
        if not math.isfinite(mae) or mae < 0:
            mae = 0.0
        low = max(0.0, prediction_usd - mae)
        high = max(low, prediction_usd + mae)
        return {
            "prediction_usd": round(prediction_usd, 2),
            "prediction_pen": round(prediction_usd * PEN_PER_USD, 2),
            "price_per_m2_usd": round(price_per_m2, 2),
            "district_median_price_m2": round(median, 2),
            "delta_vs_district_pct": round(float(delta), 2),
            "price_range_usd": {"min": round(low, 2), "max": round(high, 2)},
        }


housing_service = LimaHousingService()
