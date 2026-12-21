from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError, ok
from ..models import Usuario
from ..schemas import RegistroPublico, UsuarioSalida
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(tags=["Autenticación"])


@router.post("/login", summary="Iniciar sesión y obtener un token JWT")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(Usuario).where(Usuario.username == form.username))
    if user is None:
        # El usuario no existe: se crea con rol "usuario" (nunca administrador)
        try:
            datos = RegistroPublico(username=form.username, password=form.password)
        except ValidationError:
            raise AppError(422, "Usuario: 3 a 50 caracteres sin espacios. Contraseña: 8 a 72 caracteres")
        user = Usuario(username=datos.username, hashed_password=hash_password(datos.password), rol="usuario")
        db.add(user)
        db.commit()
        db.refresh(user)
    elif not verify_password(form.password, user.hashed_password):
        # El usuario existe, pero la contraseña no coincide
        raise AppError(401, "Credenciales incorrectas")
    if not user.activo:
        raise AppError(403, "El usuario está desactivado")
    token = create_access_token(user.username, user.rol)
    cuerpo = {
        "estado": "success",
        "mensaje": "Inicio de sesión correcto",
        "resultados": {"username": user.username, "rol": user.rol},
        # Campos estándar OAuth2 (necesarios para el botón "Authorize" de Swagger)
        "access_token": token,
        "token_type": "bearer",
    }
    return JSONResponse(content=jsonable_encoder(cuerpo))


@router.post("/register", status_code=201, summary="Registrar un usuario nuevo (rol 'usuario')")
def register(datos: RegistroPublico, db: Session = Depends(get_db)):
    if db.scalar(select(Usuario).where(Usuario.username == datos.username)):
        raise AppError(409, "El nombre de usuario ya existe")
    user = Usuario(username=datos.username, hashed_password=hash_password(datos.password), rol="usuario")
    db.add(user)
    db.commit()
    db.refresh(user)
    return ok("Usuario registrado correctamente", UsuarioSalida.model_validate(user).model_dump(), 201)


@router.get("/me", summary="Datos del usuario autenticado")
def me(user: Usuario = Depends(get_current_user)):
    return ok("Usuario actual", UsuarioSalida.model_validate(user).model_dump())
