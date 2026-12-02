"""Esquemas de entrada y salida del módulo de pronóstico turístico."""

from pydantic import BaseModel, Field


class SerieInfo(BaseModel):
    id: str
    grupo: str
    nombre: str
    total: int


class StatusResponse(BaseModel):
    fuente: str
    fecha_extraccion: str
    mensajes_crudos: int
    mensajes_limpios: int
    mensajes_en_ventanas: int
    hilos: int
    ventanas: list[str]
    modelos: list[str]
    series: list[SerieInfo]


class ForecastRequest(BaseModel):
    serie_id: str = "Total|Total del foro"
    modelo: str | None = Field(default=None, description="Vacío = mejor modelo del backtesting")
    horizonte: int = Field(default=3, ge=1, le=5)


class PuntoHistorico(BaseModel):
    ventana: str
    valor: int


class FilaBacktest(BaseModel):
    modelo: str
    mae: float
    rmse: float
    smape_pct: float
    rel_mae: float | None
    predicciones: list[float]


class PuntoPronostico(BaseModel):
    ventana: str
    pronostico: int
    lim_inf: int
    lim_sup: int


class ForecastResponse(BaseModel):
    serie_id: str
    grupo: str
    nombre: str
    modelo: str
    mejor_modelo: str
    historico: list[PuntoHistorico]
    ventanas_test: list[str]
    backtesting: list[FilaBacktest]
    pronostico: list[PuntoPronostico]
    variacion_pct: float | None
    tendencia: str
