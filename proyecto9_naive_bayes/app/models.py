from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(20), default="usuario")  # "admin" | "usuario"
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=_now)

    analisis: Mapped[list["Analisis"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )


class Analisis(Base):
    __tablename__ = "analisis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=_now)  # fecha y hora de ejecución (UTC)
    parametros: Mapped[dict] = mapped_column(JSON)  # suavizado, proporción de prueba, semilla...
    datos: Mapped[dict] = mapped_column(JSON)  # datos enviados (características y etiquetas)
    resultados: Mapped[dict] = mapped_column(JSON)  # modelo, métricas, predicciones

    usuario: Mapped["Usuario"] = relationship(back_populates="analisis")
