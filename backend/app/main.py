"""ML-LAB UNMSM — API modular de modelos de machine learning."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.district_clusters.router import router as district_clusters_router
from app.modules.image_classification.router import router as image_classification_router
from app.modules.image_classification.service import image_classification_service
from app.modules.lima_housing.router import router as lima_housing_router
from app.modules.lima_housing.service import housing_service
from app.modules.tender_portfolio.router import router as tender_portfolio_router
from app.modules.tender_portfolio.service import tender_portfolio_service
from app.modules.text_summarization.router import router as text_summarization_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # No entrena al arrancar: solo reutiliza artefactos si ya existen.
    housing_service.try_load_artifacts()
    image_classification_service.try_load_artifacts()
    tender_portfolio_service.try_load_artifacts()
    yield


app = FastAPI(title="ML-LAB UNMSM", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(lima_housing_router, prefix="/api/modules/lima-housing")
app.include_router(tender_portfolio_router, prefix="/api/modules/tender-portfolio")
app.include_router(image_classification_router, prefix="/api/modules/image-classification")
app.include_router(district_clusters_router, prefix="/api/modules/district-clusters")
app.include_router(text_summarization_router, prefix="/api/modules/text-summarization")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
