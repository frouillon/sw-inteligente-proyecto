"""Esquemas del módulo de clústeres de distritos."""

from typing import Any

from pydantic import BaseModel, Field


class VariableInfo(BaseModel):
    key: str
    label: str
    categoria: str
    help: str


class ClusterInfo(BaseModel):
    id: int
    nombre: str
    nombre_ui: str
    prioridad: str
    color: str
    indice: float
    descripcion: str
    carencias_principales: list[str]
    distritos: int
    pct_distritos: float
    viviendas: int
    pct_viviendas: float
    perfil: dict[str, float]


class DatasetInfo(BaseModel):
    rows: int
    ubigeos: int
    departamentos: int
    provincias: int
    viviendas: int
    source: str


class ModelInfo(BaseModel):
    algoritmo: str
    version: str
    n_clusters: int
    variables: int
    p95: float
    metricas: dict[str, Any]


class StatusResponse(BaseModel):
    module: str
    dataset: DatasetInfo
    model: ModelInfo
    variables: list[VariableInfo]
    clusters: list[ClusterInfo]
    promedio_nacional: dict[str, float]


class DistrictRow(BaseModel):
    ubigeo: str
    departamento: str
    provincia: str
    distrito: str
    cluster: int
    nombre_cluster_ui: str
    prioridad: str
    indice: float
    sin_agua_red: float
    agua_irregular: float
    sin_alcantarillado: float
    sin_alumbrado: float
    cocina_contaminante: float
    sin_internet: float
    sin_celular: float
    piso_tierra: float
    paredes_no_nobles: float
    techo_precario: float


class PredictRequest(BaseModel):
    sin_agua_red: float = Field(ge=0, le=100)
    agua_irregular: float = Field(ge=0, le=100)
    sin_alcantarillado: float = Field(ge=0, le=100)
    sin_alumbrado: float = Field(ge=0, le=100)
    cocina_contaminante: float = Field(ge=0, le=100)
    sin_internet: float = Field(ge=0, le=100)
    sin_celular: float = Field(ge=0, le=100)
    piso_tierra: float = Field(ge=0, le=100)
    paredes_no_nobles: float = Field(ge=0, le=100)
    techo_precario: float = Field(ge=0, le=100)


class ComparisonRow(BaseModel):
    variable: str
    etiqueta: str
    distrito: float
    cluster: float
    nacional: float
    brecha_cluster: float


class PredictResponse(BaseModel):
    cluster: int
    nombre_cluster: str
    nombre_cluster_ui: str
    prioridad: str
    color: str
    indice: float
    descripcion: str
    top_deficits: list[str]
    distancia: float
    percentil: float
    atipico: bool
    p95: float
    comparacion: list[ComparisonRow]
    lectura: str
