"""Rutas HTTP del módulo 02: portafolio de concursos públicos (OECE)."""

from fastapi import APIRouter, HTTPException

from app.modules.tender_portfolio.schemas import OptimizeRequest
from app.modules.tender_portfolio.service import tender_portfolio_service

router = APIRouter()


@router.get("/status")
def get_status() -> dict:
    return tender_portfolio_service.status()


@router.post("/optimize")
def optimize(body: OptimizeRequest) -> dict:
    if not tender_portfolio_service.is_loaded:
        raise HTTPException(
            status_code=409,
            detail="Los datos del OECE no están cargados en el servidor.",
        )
    try:
        return tender_portfolio_service.optimize(body.ficha.model_dump(), body.params.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
