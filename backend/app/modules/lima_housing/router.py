"""Rutas HTTP del módulo de tasación de Lima."""

from fastapi import APIRouter, HTTPException

from app.modules.lima_housing.schemas import (
    PredictRequest,
    PredictResponse,
    StatusResponse,
    TrainRequest,
)
from app.modules.lima_housing.service import housing_service

router = APIRouter()


@router.get("/status", response_model=StatusResponse)
def get_status() -> dict:
    return housing_service.status()


@router.post("/train", response_model=StatusResponse)
def train(body: TrainRequest) -> dict:
    try:
        return housing_service.train(body.n_estimators, body.test_size)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/predict", response_model=PredictResponse)
def predict(body: PredictRequest) -> dict:
    if not housing_service.is_trained:
        raise HTTPException(
            status_code=409,
            detail="El modelo aún no está entrenado. Pulsa Entrenar Modelo antes de tasar.",
        )
    try:
        return housing_service.predict(
            district=body.district,
            property_type=body.property_type,
            area_m2=body.area_m2,
            bedrooms=body.bedrooms,
            bathrooms=body.bathrooms,
            parking=body.parking,
            age_years=body.age_years,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
