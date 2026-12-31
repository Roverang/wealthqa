import os

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.api import router
from app.errors import DomainError

app = FastAPI(
    title="WealthQA API",
    version="1.0.0",
    description="Simulated wealth management platform. All data is synthetic. No authentication.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"code": code, "message": message}
    if details:
        body["details"] = details
    return JSONResponse({"error": body}, status_code=status)


@app.exception_handler(DomainError)
def domain_error(_: Request, exc: DomainError):
    return _error(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, exc: RequestValidationError):
    details = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]
    return _error(422, "VALIDATION_ERROR", "Request is invalid", jsonable_encoder(details))


@app.exception_handler(IntegrityError)
def integrity_error(_: Request, __: IntegrityError):
    return _error(409, "CONSTRAINT_VIOLATION", "The request conflicts with existing data")
