# Proyecto 9 · API de Clasificación Naive Bayes

Lenguajes de Programación II — API REST con **Python + FastAPI** que entrena un clasificador
**Naive Bayes Gaussiano** con los datos que envía el usuario, lo evalúa y clasifica nuevas observaciones.
Incluye base de datos, validación con Pydantic, JWT, roles, errores estandarizados, Swagger e interfaz web.

---

## 1. ¿De qué trata? (explicación del algoritmo)

Naive Bayes clasifica una observación `x` eligiendo la clase con mayor probabilidad a posteriori:

    P(clase | x)  ∝  P(clase) · Π_j  P(x_j | clase)

* **P(clase)** (a priori): proporción de observaciones de cada clase en los datos de entrenamiento.
* **P(x_j | clase)** (verosimilitud): se asume que cada variable sigue una distribución **normal** dentro de
  cada clase, con media μ y varianza σ² estimadas de los datos (versión *Gaussiana*).
* **"Naive" (ingenuo)**: supone que las variables son independientes entre sí dado la clase; por eso se multiplican.
* Se calcula con **logaritmos** (para evitar números diminutos) y se normaliza con *log-sum-exp* para obtener probabilidades.
* **Suavizado** (`suavizado` = var_smoothing): se suma una pequeña fracción de la mayor varianza para evitar divisiones por cero.

El algoritmo está implementado **desde cero con NumPy** (`app/naive_bayes.py`) y se verificó contra scikit-learn
(`tests/test_api.py`): mismas medias, varianzas y probabilidades.

**Qué devuelve la API:** probabilidades a priori, medias y varianzas por clase, exactitud, matriz de confusión,
precisión / recall / F1 por clase (y macro), predicciones de la evaluación y la clasificación, con probabilidades,
de las `nuevas_observaciones`. Si `proporcion_prueba` > 0, reserva esa fracción (estratificada) para evaluar;
si es 0, evalúa con los mismos datos de entrenamiento.

## 2. Cómo funciona (arquitectura)

```
Navegador (static/index.html + app.js)  ──HTTP/JSON──►  FastAPI (app/)  ──►  Base de datos (SQLite / MySQL)
   login, formulario, resultados                         JWT + roles + Pydantic
                                                         naive_bayes.py (cálculo real)
```

| Archivo | Función |
|---|---|
| `app/main.py` | Crea la app, rutas, CORS, crea tablas y usuarios iniciales |
| `app/config.py` | Variables de entorno (`.env`) |
| `app/models.py` | Tablas `usuarios` y `analisis` (fecha, datos, parámetros y resultados) |
| `app/schemas.py` | Modelos Pydantic (`BaseModel`/`Field`) y validaciones |
| `app/security.py` | Hash bcrypt de contraseñas y tokens JWT |
| `app/deps.py` | Verificación de token y de rol |
| `app/errors.py` | Excepciones y respuestas JSON uniformes |
| `app/naive_bayes.py` | Algoritmo y métricas |
| `app/routers/` | Endpoints (`auth`, `users`, `analisis`) |
| `static/` | Interfaz gráfica (HTML + CSS + JS) |

### Endpoints

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/login` | público | Usuario + contraseña → token JWT |
| POST | `/register` | público | Crea cuenta con rol `usuario` |
| GET | `/me` | autenticado | Datos del usuario actual |
| POST | `/naive-bayes/analizar` | usuario/admin | Entrena, evalúa, clasifica y guarda el análisis |
| GET | `/naive-bayes/analisis` | usuario/admin | Usuario: los suyos. Admin: todos |
| GET | `/naive-bayes/analisis/{id}` | dueño o admin | Detalle de un análisis |
| DELETE | `/naive-bayes/analisis/{id}` | dueño o admin | Elimina un análisis |
| GET | `/users` | admin | Lista usuarios |
| POST | `/users` | admin | Crea usuario (cualquier rol) |
| PUT | `/users/{id}` | admin | Cambia rol, estado o contraseña |
| DELETE | `/users/{id}` | admin | Elimina usuario |
| GET | `/health` | público | Estado del servicio |
| GET | `/docs` | público | Swagger UI |

Ejemplo de petición `POST /naive-bayes/analizar`:

```json
{
  "nombre": "Mi análisis",
  "nombres_variables": ["x1", "x2"],
  "caracteristicas": [[1,2],[2,1],[1,1],[2,2],[8,9],[9,8],[8,8],[9,9],[1,2],[8,9]],
  "etiquetas": ["A","A","A","A","B","B","B","B","A","B"],
  "nuevas_observaciones": [[1.5,1.5],[8.5,8.5]],
  "proporcion_prueba": 0,
  "suavizado": 1e-9
}
```

Validaciones: mínimo 10 observaciones, matriz rectangular, sin NaN/infinito, igual cantidad de filas y etiquetas,
mínimo 2 clases y 3 observaciones por clase, nombres de variables coherentes, rangos de `proporcion_prueba` (0–0.5)
y `suavizado` (0–1). Los errores salen como `{"estado":"error","mensaje":...,"errores":[{"campo":...,"detalle":...}]}`.

Roles: **admin** (gestiona usuarios, ve todos los análisis) y **usuario** (ejecuta análisis y ve solo los suyos).

---

## 3. Ejecutar en Mac (paso a paso)

Abre la app **Terminal** y ejecuta:

**1) Verifica Python 3.10 o superior**
```bash
python3 --version
```
Si es menor a 3.10 o no existe: instala [Homebrew](https://brew.sh) y luego `brew install python@3.12`
(usa `python3.12` en lugar de `python3` en el paso 3).

**2) Entra a la carpeta del proyecto** (descomprime el ZIP antes)
```bash
cd ~/Downloads/proyecto9_naive_bayes
```

**3) Crea y activa el entorno virtual**
```bash
python3 -m venv .venv
source .venv/bin/activate
```
Verás `(.venv)` al inicio de la línea.

**4) Instala las dependencias**
```bash
pip install -r requirements.txt
```

**5) Configura las variables de entorno**
```bash
cp .env.example .env
```
Edita `.env` (con `open -e .env`) y cambia `SECRET_KEY` por una clave propia. Para generarla:
`openssl rand -hex 32`. También puedes cambiar `ADMIN_PASSWORD` y `DEMO_PASSWORD`.

**6) Inicia el servidor**
```bash
uvicorn app.main:app --reload
```

**7) Abre en el navegador**
* Interfaz gráfica: http://127.0.0.1:8000
* Swagger: http://127.0.0.1:8000/docs

Usuarios de prueba (los de tu `.env`; por defecto del `.env.example`):

| Rol | Usuario | Contraseña |
|---|---|---|
| Administrador | `admin` | `Admin12345` |
| Usuario | `usuario` | `Usuario12345` |

**Probar:** inicia sesión → *Nuevo análisis* → **Cargar ejemplo Iris** → **Ejecutar análisis**.
Para ver una validación de error, borra casi todas las filas del CSV y ejecuta.
Para detener el servidor: `Ctrl + C`. Para volver a usarlo otro día: `cd` a la carpeta,
`source .venv/bin/activate` y `uvicorn app.main:app --reload`.

**Tests (opcional):**
```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

**Errores comunes en Mac**
* `command not found: python3` → instala Python con Homebrew.
* `Falta la variable de entorno SECRET_KEY` → no creaste `.env` (paso 5) o no estás dentro de la carpeta.
* `Address already in use` → otro programa usa el puerto; usa `uvicorn app.main:app --reload --port 8001`.

---

## 4. Despliegue con URL pública (requisito del PDF)

Opción gratuita: **Render** (https://render.com).

1. Sube la carpeta a un repositorio de GitHub (el `.gitignore` ya excluye `.env` y la base de datos).
2. En Render: **New → Blueprint** (usa `render.yaml`) o **New → Web Service** con:
   * Build Command: `pip install -r requirements.txt`
   * Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. En *Environment* define: `SECRET_KEY` (clave larga aleatoria), `ADMIN_PASSWORD`, `DEMO_PASSWORD`
   (y opcionalmente `ADMIN_USERNAME`, `DEMO_USERNAME`).
4. Al terminar tendrás una URL como `https://api-naive-bayes.onrender.com`:
   la interfaz está en `/` y Swagger en `/docs`. Esa es la URL que entregas (API e interfaz comparten dirección).
5. Pruébala desde otro dispositivo (por ejemplo, tu celular con datos móviles).

Notas:
* En el plan gratuito de Render el servicio "se duerme" tras inactividad: abre la URL unos minutos antes de exponer.
* Con SQLite en Render gratuito el archivo se borra en cada redespliegue (los usuarios iniciales se recrean solos).
  Para datos permanentes usa MySQL externo y define `DATABASE_URL=mysql+pymysql://usuario:clave@host:3306/bd`
  (el código ya lo soporta; las tablas se crean automáticamente).

## 5. Entregables del PDF

* **ZIP del código**: este proyecto (con `.env.example`, sin `.env` ni claves reales).
* **Memoria descriptiva**: usa las secciones 1–2 de este README + capturas de pantalla de la interfaz, Swagger y la URL pública.
* **Exposición**: problema → algoritmo → arquitectura → login → permisos por rol → análisis en la interfaz →
  resultados → validación con datos incorrectos → Swagger → API desde la URL pública.
