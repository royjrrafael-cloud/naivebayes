import math
import re
from datetime import datetime
from typing import List, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator

MIN_OBSERVACIONES = 10


class LoginRespuesta(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UsuarioCrear(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Nombre de usuario (3-50 caracteres)")
    password: str = Field(..., min_length=8, max_length=72, description="Contraseña (8-72 caracteres)")
    rol: str = Field("usuario", description="'admin' o 'usuario'")

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", v):
            raise ValueError("Solo se permiten letras, números, '_', '.' y '-'")
        return v

    @field_validator("rol")
    @classmethod
    def _rol(cls, v: str) -> str:
        if v not in ("admin", "usuario"):
            raise ValueError("El rol debe ser 'admin' o 'usuario'")
        return v


class RegistroPublico(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=72)

    _u = field_validator("username")(UsuarioCrear._username.__func__)


class UsuarioActualizar(BaseModel):
    password: Optional[str] = Field(None, min_length=8, max_length=72)
    rol: Optional[str] = None
    activo: Optional[bool] = None

    @field_validator("rol")
    @classmethod
    def _rol(cls, v):
        if v is not None and v not in ("admin", "usuario"):
            raise ValueError("El rol debe ser 'admin' o 'usuario'")
        return v


class UsuarioSalida(BaseModel):
    id: int
    username: str
    rol: str
    activo: bool
    creado_en: datetime

    model_config = {"from_attributes": True}


Etiqueta = Union[str, int, float]


class NaiveBayesEntrada(BaseModel):
    nombre: str = Field("Análisis Naive Bayes", min_length=1, max_length=120, description="Nombre del análisis")
    nombres_variables: Optional[List[str]] = Field(None, description="Nombres de las variables predictoras")
    caracteristicas: List[List[float]] = Field(
        ..., description="Matriz de datos: una fila por observación, una columna por variable"
    )
    etiquetas: List[Etiqueta] = Field(..., description="Clase de cada observación (misma longitud que 'caracteristicas')")
    nuevas_observaciones: Optional[List[List[float]]] = Field(
        None, description="Observaciones sin clase que se desean clasificar"
    )
    suavizado: float = Field(1e-9, ge=0, le=1, description="var_smoothing: fracción de la mayor varianza sumada a todas")
    proporcion_prueba: float = Field(
        0.0, ge=0, le=0.5, description="Fracción de datos reservada para evaluar (0 = evaluar con los mismos datos)"
    )
    semilla: Optional[int] = Field(42, ge=0, le=2**31 - 1, description="Semilla aleatoria de la partición")

    @field_validator("etiquetas")
    @classmethod
    def _etiquetas(cls, v):
        out = []
        for e in v:
            if isinstance(e, float) and not math.isfinite(e):
                raise ValueError("Las etiquetas no pueden ser NaN o infinito")
            s = str(e).strip()
            if s == "":
                raise ValueError("Las etiquetas no pueden estar vacías")
            out.append(s)
        return out

    @model_validator(mode="after")
    def _validar(self):
        X, y = self.caracteristicas, self.etiquetas
        if len(X) < MIN_OBSERVACIONES:
            raise ValueError(
                f"Cantidad insuficiente de observaciones: se requieren al menos {MIN_OBSERVACIONES} y se recibieron {len(X)}"
            )
        if len(X) != len(y):
            raise ValueError(
                f"'caracteristicas' ({len(X)} filas) y 'etiquetas' ({len(y)}) deben tener la misma cantidad de observaciones"
            )
        k = len(X[0])
        if k < 1:
            raise ValueError("Cada observación debe tener al menos una variable")
        for i, fila in enumerate(X):
            if len(fila) != k:
                raise ValueError(f"La fila {i + 1} tiene {len(fila)} valores; se esperaban {k}")
            if any(not math.isfinite(v) for v in fila):
                raise ValueError(f"La fila {i + 1} contiene valores no permitidos (NaN o infinito)")
        conteo = {}
        for c in y:
            conteo[c] = conteo.get(c, 0) + 1
        if len(conteo) < 2:
            raise ValueError("Se necesitan al menos 2 clases distintas en 'etiquetas'")
        pocas = [c for c, n in conteo.items() if n < 3]
        if pocas:
            raise ValueError(f"Cada clase requiere al menos 3 observaciones (insuficientes: {', '.join(pocas)})")
        if self.nombres_variables is None:
            self.nombres_variables = [f"x{j + 1}" for j in range(k)]
        else:
            if len(self.nombres_variables) != k:
                raise ValueError(
                    f"'nombres_variables' tiene {len(self.nombres_variables)} nombres pero los datos tienen {k} variables"
                )
            if len(set(self.nombres_variables)) != k:
                raise ValueError("Los nombres de las variables no pueden repetirse")
        if self.nuevas_observaciones:
            for i, fila in enumerate(self.nuevas_observaciones):
                if len(fila) != k:
                    raise ValueError(
                        f"La nueva observación {i + 1} tiene {len(fila)} valores; se esperaban {k}"
                    )
                if any(not math.isfinite(v) for v in fila):
                    raise ValueError(f"La nueva observación {i + 1} contiene valores no permitidos")
        return self
