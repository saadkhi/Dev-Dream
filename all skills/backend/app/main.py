import logging
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import router as api_router
from app.config import get_settings
from app.database import database_is_ready

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(message)s")
logger = logging.getLogger("agent_directory")

app = FastAPI(title="AI Agent Directory API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


def _error(request: Request, code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "request_id": getattr(request.state, "request_id", None)}},
    )


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    code = "not_found" if exc.status_code == 404 else "request_error"
    return _error(request, code, str(exc.detail), exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return _error(request, "invalid_request", "One or more request parameters are invalid.", 422)


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    logger.error(
        "Unhandled request failure; request_id=%s error_type=%s",
        getattr(request.state, "request_id", "unknown"),
        type(exc).__name__,
    )
    return _error(request, "internal_error", "The request could not be completed.", 500)


@app.get("/health/live", include_in_schema=False)
def live():
    return {"status": "alive"}


@app.get("/health/ready", include_in_schema=False)
def ready():
    if not database_is_ready():
        return JSONResponse(status_code=503, content={"status": "not_ready"})
    return {"status": "ready"}


app.include_router(api_router, prefix="/api/v1")
