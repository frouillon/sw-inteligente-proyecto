"""Rutas HTTP del módulo de resumen abstractivo."""

from fastapi import APIRouter, HTTPException

from app.modules.text_summarization.schemas import (
    StatusResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from app.modules.text_summarization.service import text_summarization_service

router = APIRouter()


@router.get("/status", response_model=StatusResponse)
def get_status() -> dict:
    try:
        return text_summarization_service.status()
    except Exception as exc:
        raise HTTPException(status_code=500, detail="No se pudo obtener el estado del módulo.") from exc


@router.post("/summarize", response_model=SummarizeResponse)
def summarize(body: SummarizeRequest) -> dict:
    try:
        return text_summarization_service.summarize(
            text=body.text,
            reference_summary=body.reference_summary,
            max_length=body.max_length,
            min_length=body.min_length,
            num_beams=body.num_beams,
            chunk_max_words=body.chunk_max_words,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Error interno al generar el resumen.") from exc
