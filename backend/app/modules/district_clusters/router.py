"""Rutas HTTP del módulo de clústeres de distritos."""

import json

from fastapi import APIRouter, Response

from app.modules.district_clusters.schemas import (
    DistrictRow,
    PredictRequest,
    PredictResponse,
    StatusResponse,
)
from app.modules.district_clusters.service import district_clusters_service

router = APIRouter()


@router.get("/status", response_model=StatusResponse)
def get_status() -> dict:
    return district_clusters_service.status()


@router.get("/districts", response_model=list[DistrictRow])
def get_districts() -> list[dict]:
    return district_clusters_service.districts()


@router.get("/geojson")
def get_geojson() -> Response:
    payload = json.dumps(district_clusters_service.geojson(), ensure_ascii=False)
    return Response(content=payload, media_type="application/json")


@router.post("/predict", response_model=PredictResponse)
def predict(body: PredictRequest) -> dict:
    return district_clusters_service.predict(body.model_dump())
