from fastapi import APIRouter, File, HTTPException, UploadFile

from app.modules.image_classification.schemas import PredictResponse, StatusResponse
from app.modules.image_classification.service import (
    MAX_UPLOAD_BYTES,
    image_classification_service,
)

router = APIRouter()

ALLOWED_TYPES = ("image/jpeg", "image/png")
# Primeros bytes de un JPEG y de un PNG. El tipo declarado por el cliente no basta.
IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")
INVALID_TYPE_MESSAGE = "Formato no admitido. Sube una imagen JPEG o PNG."


@router.get("/status", response_model=StatusResponse)
def get_status() -> dict:
    return image_classification_service.status()


@router.post("/predict", response_model=PredictResponse)
def predict(file: UploadFile = File(...)) -> dict:
    if not image_classification_service.is_loaded:
        raise HTTPException(
            status_code=409,
            detail="El modelo de clasificación de billetes no está cargado en el servidor.",
        )
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=INVALID_TYPE_MESSAGE)
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        max_mb = MAX_UPLOAD_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"La imagen supera el tamaño máximo de {max_mb} MB.",
        )
    if not data:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if not data.startswith(IMAGE_SIGNATURES):
        raise HTTPException(status_code=415, detail=INVALID_TYPE_MESSAGE)
    try:
        return image_classification_service.predict(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
