"""Excepciones propias y respuestas JSON estandarizadas."""
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status_code: int, mensaje: str, errores: Optional[list] = None):
        self.status_code = status_code
        self.mensaje = mensaje
        self.errores = errores or []


def ok(mensaje: str, resultados: Any = None, status_code: int = 200, **extra) -> JSONResponse:
    from fastapi.encoders import jsonable_encoder

    cuerpo = {"estado": "success", "mensaje": mensaje, "resultados": resultados}
    cuerpo.update(extra)
    return JSONResponse(status_code=status_code, content=jsonable_encoder(cuerpo))


def _error(status_code: int, mensaje: str, errores: Optional[list] = None, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"estado": "error", "mensaje": mensaje, "errores": errores or []},
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return _error(exc.status_code, exc.mensaje, exc.errores)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        errores = []
        for e in exc.errors():
            loc = [str(p) for p in e["loc"] if p not in ("body", "query", "path")]
            campo = ".".join(loc) or "datos"
            detalle = e["msg"].replace("Value error, ", "")
            errores.append({"campo": campo, "detalle": detalle})
        return _error(422, "Los datos enviados son incorrectos", errores)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        mensajes = {404: "Recurso no encontrado", 405: "Método no permitido"}
        mensaje = exc.detail if isinstance(exc.detail, str) else mensajes.get(exc.status_code, "Error")
        if exc.status_code in mensajes and exc.detail in ("Not Found", "Method Not Allowed"):
            mensaje = mensajes[exc.status_code]
        return _error(exc.status_code, mensaje, headers=getattr(exc, "headers", None))

    @app.exception_handler(SQLAlchemyError)
    async def _db(_: Request, exc: SQLAlchemyError):
        return _error(503, "Error de conexión o consulta con la base de datos")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        return _error(500, "Error interno del servidor")
