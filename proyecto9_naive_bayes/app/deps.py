import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .errors import AppError
from .models import Usuario
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login", auto_error=False)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Usuario:
    if not token:
        raise AppError(401, "Token ausente: inicia sesión para continuar")
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise AppError(401, "El token ha expirado, inicia sesión nuevamente")
    except jwt.PyJWTError:
        raise AppError(401, "Token inválido")
    user = db.scalar(select(Usuario).where(Usuario.username == payload.get("sub")))
    if user is None or not user.activo:
        raise AppError(401, "Usuario inexistente o desactivado")
    return user


def require_admin(user: Usuario = Depends(get_current_user)) -> Usuario:
    if user.rol != "admin":
        raise AppError(403, "No tienes permisos para realizar esta acción (se requiere rol administrador)")
    return user
