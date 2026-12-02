"""Rutas HTTP del módulo 02 (series temporales de demanda turística)."""

from fastapi import APIRouter, HTTPException

from app.modules.tourism_forecast.schemas import ForecastRequest, ForecastResponse, StatusResponse
from app.modules.tourism_forecast.service import tourism_forecast_service

router = APIRouter()


@router.get("/status", response_model=StatusResponse)
def get_status() -> dict:
    try:
        return tourism_forecast_service.status()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/forecast", response_model=ForecastResponse)
def forecast(body: ForecastRequest) -> dict:
    try:
        return tourism_forecast_service.forecast(body.serie_id, body.modelo, body.horizonte)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
