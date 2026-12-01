"""Esquemas de entrada del módulo 02 (portafolio de concursos OECE).

Las respuestas son estructuras anidadas grandes (embudo, candidatos, historial del AG...);
se documentan en el informe técnico y en frontend/src/api/client.ts.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

CategoriaOCDS = Literal["goods", "services", "works"]


class Ficha(BaseModel):
    """Ficha técnica de la empresa que postula a concursos públicos."""

    rubro_keywords: list[str] = Field(min_length=1, max_length=80)
    categorias: list[CategoriaOCDS] = Field(min_length=1)
    capacidad_financiera: float = Field(ge=10_000, le=50_000_000)
    monto_minimo_interes: float = Field(ge=0, le=5_000_000)
    presupuesto_postulaciones: float = Field(ge=5_000, le=5_000_000)
    experiencia_anios: float = Field(ge=0, le=60)
    personal_disponible: int = Field(ge=1, le=500)
    capacidad_operativa: int = Field(ge=1, le=20)
    departamento_base: str = Field(min_length=2, max_length=40)
    cobertura: Literal["nacional", "regional"]
    departamentos_cobertura: list[str] = Field(default_factory=list)
    ventana_disponible: tuple[str, str] = ("2026-09-01", "2027-06-30")

    @field_validator("rubro_keywords")
    @classmethod
    def limpiar_keywords(cls, value: list[str]) -> list[str]:
        limpias = [v.strip() for v in value if v and v.strip()]
        if not limpias:
            raise ValueError("Indica al menos una palabra clave del rubro.")
        return limpias

    @field_validator("departamento_base")
    @classmethod
    def mayusculas(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("departamentos_cobertura")
    @classmethod
    def mayusculas_lista(cls, value: list[str]) -> list[str]:
        return [v.strip().upper() for v in value if v and v.strip()]

    @model_validator(mode="after")
    def coherencia(self) -> "Ficha":
        if self.monto_minimo_interes >= self.capacidad_financiera:
            raise ValueError("El monto mínimo de interés debe ser menor que la capacidad financiera.")
        return self


class ParametrosModelo(BaseModel):
    lambda_riesgo: float = Field(default=1.0, ge=0, le=6)
    forma: Literal["descuento", "resta"] = "descuento"
    penalidades: bool = False
    umbral: float = Field(default=60, ge=0, le=90)
    top_n: int = Field(default=15, ge=5, le=25)
    poblacion: int = Field(default=80, ge=20, le=200)
    generaciones: int = Field(default=150, ge=20, le=400)
    p_mut: float | None = Field(default=None, ge=0.01, le=0.3)


class OptimizeRequest(BaseModel):
    ficha: Ficha
    params: ParametrosModelo = ParametrosModelo()
