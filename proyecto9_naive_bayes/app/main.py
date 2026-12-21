from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import config
from .database import Base, SessionLocal, engine
from .errors import ok, register_exception_handlers
from .models import Usuario
from .routers import analisis, auth, users
from .security import hash_password

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _crear_usuario_si_no_existe(db, username: str, password: str, rol: str) -> None:
    if not username or not password:
        return
    if db.scalar(select(Usuario).where(Usuario.username == username)) is None:
        db.add(Usuario(username=username, hashed_password=hash_password(password), rol=rol))
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        _crear_usuario_si_no_existe(db, config.ADMIN_USERNAME, config.ADMIN_PASSWORD, "admin")
        _crear_usuario_si_no_existe(db, config.DEMO_USERNAME, config.DEMO_PASSWORD, "usuario")
    yield


app = FastAPI(
    title="API de Clasificación Naive Bayes",
    description=(
        "API REST (FastAPI) que entrena un clasificador **Naive Bayes Gaussiano** con los datos enviados, "
        "evalúa el modelo y clasifica nuevas observaciones. Incluye autenticación JWT, roles "
        "(administrador / usuario) y persistencia de los análisis.\n\n"
        "Para probar en esta página: `POST /login` → botón **Authorize** (usuario y contraseña)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(analisis.router)


@app.get("/health", tags=["Sistema"], summary="Estado del servicio")
def health():
    return ok("Servicio operativo", {"version": app.version})


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(STATIC_DIR / "index.html")
