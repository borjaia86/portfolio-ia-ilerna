import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.utils.schema_validation import validate_portfolio_data

# Uvicorn no configura el logger raíz de la app por defecto: sin esto,
# `logging.getLogger(__name__).info(...)` en cualquier módulo quedaría en
# silencio aunque el access log de uvicorn siga mostrando cada request.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Guardarraíl de arranque: con datos que no cumplen su JSON Schema la API
    # no arranca, así el agente nunca responde a partir de datos mal formados.
    errors = validate_portfolio_data()
    if errors:
        detail = "\n".join(f"  - {error}" for error in errors)
        raise RuntimeError(f"Los datos del portfolio no cumplen su JSON Schema:\n{detail}")
    logger.info("Datos del portfolio validados contra su JSON Schema")
    yield


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health")
def health_check():
    return {"status": "ok"}
