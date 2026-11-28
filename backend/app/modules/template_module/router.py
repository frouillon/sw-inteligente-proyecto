"""Router de ejemplo para nuevos módulos del laboratorio.

Cada integrante copia esta carpeta, registra su router en app/main.py
y añade la entrada correspondiente en frontend/src/registry/modulesRegistry.tsx.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
@router.get("/status")
def module_status() -> dict[str, str]:
    return {
        "module": "template",
        "message": "Reemplaza este router por tu módulo.",
    }
