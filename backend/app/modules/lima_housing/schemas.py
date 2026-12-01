"""Esquemas del módulo de tasación de Lima Metropolitana."""

from pydantic import BaseModel, field_validator


class FeatureImportance(BaseModel):
    name: str
    importance: float


class DatasetStats(BaseModel):
    rows_raw: int
    rows_clean: int
    n_districts: int
    n_property_types: int
    median_price_usd: float
    # "fallback" = muestra sintética; "csv:<archivo>" = datos reales de data/lima_housing/
    data_origin: str = "fallback"


class TrainingReport(BaseModel):
    r2: float
    mae_usd: float
    rmse_usd: float
    mape_pct: float
    training_time_sec: float
    feature_importance: list[FeatureImportance]
    n_estimators: int
    test_size: float
    rows_train: int
    rows_test: int


class StatusResponse(BaseModel):
    is_trained: bool
    trained_at: str | None = None
    districts: list[str]
    property_types: list[str]
    dataset_stats: DatasetStats
    training_report: TrainingReport | None = None


class TrainRequest(BaseModel):
    n_estimators: int = 200
    test_size: float = 0.2

    @field_validator("n_estimators")
    @classmethod
    def check_estimators(cls, value: int) -> int:
        if value not in (100, 200, 300):
            raise ValueError("n_estimators debe ser 100, 200 o 300")
        return value

    @field_validator("test_size")
    @classmethod
    def check_test_size(cls, value: float) -> float:
        if not 0.1 <= value <= 0.4:
            raise ValueError("test_size debe estar entre 0.1 y 0.4")
        return value


class PredictRequest(BaseModel):
    district: str
    property_type: str
    area_m2: float
    bedrooms: float
    bathrooms: float
    parking: float
    age_years: float

    @field_validator("district", "property_type")
    @classmethod
    def normalize_label(cls, value: str) -> str:
        text = " ".join(value.strip().split()).upper()
        if not text:
            raise ValueError("El distrito y el tipo de inmueble son obligatorios")
        return text

    @field_validator("area_m2")
    @classmethod
    def check_area(cls, value: float) -> float:
        if not 15 <= value <= 2000:
            raise ValueError("El área debe estar entre 15 y 2000 m²")
        return value

    @field_validator("bedrooms")
    @classmethod
    def check_bedrooms(cls, value: float) -> float:
        if not 0 <= value <= 12:
            raise ValueError("Los dormitorios deben estar entre 0 y 12")
        return value

    @field_validator("bathrooms")
    @classmethod
    def check_bathrooms(cls, value: float) -> float:
        if not 0 <= value <= 12:
            raise ValueError("Los baños deben estar entre 0 y 12")
        return value

    @field_validator("parking")
    @classmethod
    def check_parking(cls, value: float) -> float:
        if not 0 <= value <= 10:
            raise ValueError("Las cocheras deben estar entre 0 y 10")
        return value

    @field_validator("age_years")
    @classmethod
    def check_age(cls, value: float) -> float:
        if not 0 <= value <= 120:
            raise ValueError("La antigüedad debe estar entre 0 y 120 años")
        return value


class PriceRangeUsd(BaseModel):
    min: float
    max: float


class PredictResponse(BaseModel):
    prediction_usd: float
    prediction_pen: float
    price_per_m2_usd: float
    district_median_price_m2: float
    delta_vs_district_pct: float
    price_range_usd: PriceRangeUsd
