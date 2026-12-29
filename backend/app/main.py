import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import settings
from app.services.errors import ExternalServiceError, InvalidPositionError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx et googleapiclient écrivent les URL complètes, donc la clé YouTube, dans les journaux.
for noisy in ("httpx", "googleapiclient"):
    logging.getLogger(noisy).setLevel(logging.ERROR)

app = FastAPI(title="Agent IA ouvertures d'échecs – FFE", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)


@app.exception_handler(InvalidPositionError)
def invalid_position(_: Request, exc: InvalidPositionError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(ExternalServiceError)
def service_unavailable(_: Request, exc: ExternalServiceError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=503)
