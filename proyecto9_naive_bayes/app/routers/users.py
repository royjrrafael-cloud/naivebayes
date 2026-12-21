from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..errors import AppError, ok
from ..models import Analisis, Usuario
from ..schemas import UsuarioActualizar, UsuarioCrear, UsuarioSalida
from ..security import hash_password

router = APIRouter(prefix="/users", tags=["Gestión de usuarios (solo administrador)"])


def _salida(u: Usuario) -> dict:
    return UsuarioSalida.model_validate(u).model_dump()


def _get_or_404(db: Session, user_id: int) -> Usuario:
    u = db.get(Usuario, user_id)
    if u is None:
        raise AppError(404, "El usuario solicitado no existe")
    return u


@router.get("", summary="Listar usuarios")
def listar(db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    usuarios = db.scalars(select(Usuario).order_by(Usuario.id)).all()
    conteos = dict(db.execute(select(Analisis.usuario_id, func.count()).group_by(Analisis.usuario_id)).all())
    data = [{**_salida(u), "n_analisis": conteos.get(u.id, 0)} for u in usuarios]
    return ok("Listado de usuarios", data)


@router.post("", status_code=201, summary="Crear usuario (con cualquier rol)")
def crear(datos: UsuarioCrear, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    if db.scalar(select(Usuario).where(Usuario.username == datos.username)):
        raise AppError(409, "El nombre de usuario ya existe")
    u = Usuario(username=datos.username, hashed_password=hash_password(datos.password), rol=datos.rol)
    db.add(u)
    db.commit()
    db.refresh(u)
    return ok("Usuario creado correctamente", _salida(u), 201)


@router.put("/{user_id}", summary="Actualizar rol, estado o contraseña")
def actualizar(user_id: int, datos: UsuarioActualizar, db: Session = Depends(get_db), admin: Usuario = Depends(require_admin)):
    u = _get_or_404(db, user_id)
    if u.id == admin.id and (datos.rol == "usuario" or datos.activo is False):
        raise AppError(400, "No puedes quitarte el rol de administrador ni desactivarte a ti mismo")
    if datos.rol is not None:
        u.rol = datos.rol
    if datos.activo is not None:
        u.activo = datos.activo
    if datos.password is not None:
        u.hashed_password = hash_password(datos.password)
    db.commit()
    db.refresh(u)
    return ok("Usuario actualizado correctamente", _salida(u))


@router.delete("/{user_id}", summary="Eliminar usuario y sus análisis")
def eliminar(user_id: int, db: Session = Depends(get_db), admin: Usuario = Depends(require_admin)):
    u = _get_or_404(db, user_id)
    if u.id == admin.id:
        raise AppError(400, "No puedes eliminar tu propia cuenta")
    db.delete(u)
    db.commit()
    return ok("Usuario eliminado correctamente")
