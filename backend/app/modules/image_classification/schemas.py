from pydantic import BaseModel, ConfigDict


class Metrics(BaseModel):
    accuracy: float
    macro_f1: float
    confusion_matrix: list[list[int]]
    classes: list[str]
    num_test_images: int


class StatusResponse(BaseModel):
    # Permite el campo model_loaded sin chocar con el prefijo reservado "model_".
    model_config = ConfigDict(protected_namespaces=())

    model_loaded: bool
    classes: list[str]
    metrics: Metrics | None
    confidence_threshold: float


class ClassProbability(BaseModel):
    class_name: str
    denomination: int
    side: str
    series: str
    probability: float


class PredictResponse(BaseModel):
    predicted_class: str
    denomination: int
    side: str
    series: str
    confidence: float
    top5: list[ClassProbability]
    low_confidence: bool
