from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError, ok
from ..models import Analisis, Usuario
from ..naive_bayes import ejecutar_analisis
from ..schemas import NaiveBayesEntrada

router = APIRouter(prefix="/naive-bayes", tags=["Clasificación Naive Bayes"])


def _detalle(a: Analisis, incluir_datos: bool = True) -> dict:
    d = {
        "id": a.id,
        "usuario": a.usuario.username,
        "nombre": a.nombre,
        "fecha": a.fecha.isoformat() + "Z",
        "parametros": a.parametros,
        "resultados": a.resultados,
    }
    if incluir_datos:
        d["datos"] = a.datos
    return d


@router.post("/analizar", status_code=201, summary="Entrenar el modelo, evaluarlo y clasificar nuevas observaciones")
def analizar(datos: NaiveBayesEntrada, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    """Entrena un clasificador **Naive Bayes Gaussiano** con los datos enviados.

    Devuelve probabilidades a priori, medias y varianzas por clase, exactitud, matriz de confusión,
    precisión/recall/F1 por clase y la clasificación (con probabilidades) de `nuevas_observaciones`.
    El análisis queda guardado en la base de datos.
    """
    try:
        resultados = ejecutar_analisis(
            caracteristicas=datos.caracteristicas,
            etiquetas=datos.etiquetas,
            nombres_variables=datos.nombres_variables,
            nuevas_observaciones=datos.nuevas_observaciones,
            suavizado=datos.suavizado,
            proporcion_prueba=datos.proporcion_prueba,
            semilla=datos.semilla,
        )
    except ValueError as e:
        raise AppError(422, "Los datos enviados no permiten ejecutar el análisis",
                       [{"campo": "datos", "detalle": str(e)}])
    except Exception:
        raise AppError(500, "Error durante el procesamiento estadístico")

    registro = Analisis(
        usuario_id=user.id,
        nombre=datos.nombre,
        parametros={
            "suavizado": datos.suavizado,
            "proporcion_prueba": datos.proporcion_prueba,
            "semilla": datos.semilla,
        },
        datos={
            "nombres_variables": datos.nombres_variables,
            "caracteristicas": datos.caracteristicas,
            "etiquetas": datos.etiquetas,
            "nuevas_observaciones": datos.nuevas_observaciones,
        },
        resultados=resultados,
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)
    return ok("Análisis realizado correctamente", {"id_analisis": registro.id, **resultados}, 201)


@router.get("/analisis", summary="Listar análisis (usuario: los propios; administrador: todos)")
def listar(
    todos: Optional[bool] = Query(None, description="Solo administrador: ver análisis de todos los usuarios"),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    consulta = select(Analisis).order_by(Analisis.id.desc())
    if user.rol != "admin" or todos is False:
        consulta = consulta.where(Analisis.usuario_id == user.id)
    filas = db.scalars(consulta).all()
    data = [
        {
            "id": a.id,
            "usuario": a.usuario.username,
            "nombre": a.nombre,
            "fecha": a.fecha.isoformat() + "Z",
            "exactitud": a.resultados["evaluacion"]["exactitud"],
            "n_observaciones": a.resultados["resumen"]["n_observaciones_total"],
            "clases": a.resultados["resumen"]["clases"],
        }
        for a in filas
    ]
    return ok("Listado de análisis", data)


def _obtener(db: Session, id_: int, user: Usuario) -> Analisis:
    a = db.get(Analisis, id_)
    if a is None:
        raise AppError(404, "El análisis solicitado no existe")
    if a.usuario_id != user.id and user.rol != "admin":
        raise AppError(403, "No tienes permisos para acceder a este análisis")
    return a


@router.get("/analisis/{id_analisis}", summary="Consultar un análisis guardado")
def detalle(id_analisis: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return ok("Detalle del análisis", _detalle(_obtener(db, id_analisis, user)))


@router.delete("/analisis/{id_analisis}", summary="Eliminar un análisis guardado")
def eliminar(id_analisis: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    a = _obtener(db, id_analisis, user)
    db.delete(a)
    db.commit()
    return ok("Análisis eliminado correctamente")
