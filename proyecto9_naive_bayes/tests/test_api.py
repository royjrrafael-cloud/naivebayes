import os

os.environ["SECRET_KEY"] = "clave-de-pruebas"
os.environ["DATABASE_URL"] = "sqlite:///./test_nb.db"
os.environ["ADMIN_PASSWORD"] = "Admin12345"
os.environ["DEMO_PASSWORD"] = "Usuario12345"

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.datasets import load_iris
from sklearn.naive_bayes import GaussianNB as SkGNB

from app.main import app


@pytest.fixture(scope="module")
def client():
    if os.path.exists("test_nb.db"):
        os.remove("test_nb.db")
    with TestClient(app) as c:
        yield c
    if os.path.exists("test_nb.db"):
        os.remove("test_nb.db")


def token(client, u, p):
    r = client.post("/login", data={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def iris_body(**kw):
    d = load_iris()
    body = {
        "nombre": "iris",
        "nombres_variables": ["a", "b", "c", "d"],
        "caracteristicas": d.data.tolist(),
        "etiquetas": [d.target_names[t] for t in d.target],
        "nuevas_observaciones": [[5.0, 3.4, 1.5, 0.2], [6.9, 3.1, 5.8, 2.1]],
    }
    body.update(kw)
    return body


def test_coincide_con_sklearn(client):
    h = token(client, "usuario", "Usuario12345")
    r = client.post("/naive-bayes/analizar", json=iris_body(), headers=h)
    assert r.status_code == 201, r.text
    res = r.json()["resultados"]
    d = load_iris()
    sk = SkGNB().fit(d.data, d.target)
    assert res["evaluacion"]["exactitud"] == pytest.approx(sk.score(d.data, d.target), abs=1e-6)
    nombres = list(d.target_names)
    for fila, esperado in zip(res["predicciones_nuevas"], sk.predict_proba([[5.0, 3.4, 1.5, 0.2], [6.9, 3.1, 5.8, 2.1]])):
        for i, c in enumerate(nombres):
            assert fila["probabilidades"][c] == pytest.approx(esperado[i], abs=1e-5)
    for i, c in enumerate(nombres):
        assert res["modelo"]["medias"][c]["a"] == pytest.approx(sk.theta_[i][0], abs=1e-5)
        assert res["modelo"]["varianzas"][c]["d"] == pytest.approx(sk.var_[i][3], abs=1e-5)


def test_particion_prueba(client):
    h = token(client, "usuario", "Usuario12345")
    r = client.post("/naive-bayes/analizar", json=iris_body(proporcion_prueba=0.3), headers=h)
    res = r.json()["resultados"]
    assert res["evaluacion"]["conjunto"] == "prueba"
    assert res["resumen"]["n_entrenamiento"] + res["resumen"]["n_prueba"] == 150
    assert res["evaluacion"]["exactitud"] > 0.85


def test_login_incorrecto(client):
    r = client.post("/login", data={"username": "usuario", "password": "mala"})
    assert r.status_code == 401 and r.json()["estado"] == "error"


def test_sin_token_y_token_invalido(client):
    assert client.get("/naive-bayes/analisis").status_code == 401
    r = client.get("/naive-bayes/analisis", headers={"Authorization": "Bearer xxx"})
    assert r.status_code == 401 and r.json()["mensaje"] == "Token inválido"


def test_roles(client):
    hu = token(client, "usuario", "Usuario12345")
    ha = token(client, "admin", "Admin12345")
    assert client.get("/users", headers=hu).status_code == 403
    assert client.get("/users", headers=ha).status_code == 200
    # el admin ve todos; el usuario solo los suyos
    client.post("/naive-bayes/analizar", json=iris_body(), headers=ha)
    todos = client.get("/naive-bayes/analisis", headers=ha).json()["resultados"]
    suyos = client.get("/naive-bayes/analisis", headers=hu).json()["resultados"]
    assert {a["usuario"] for a in todos} == {"admin", "usuario"}
    assert {a["usuario"] for a in suyos} == {"usuario"}
    id_admin = [a["id"] for a in todos if a["usuario"] == "admin"][0]
    assert client.get(f"/naive-bayes/analisis/{id_admin}", headers=hu).status_code == 403
    assert client.get("/naive-bayes/analisis/99999", headers=hu).status_code == 404


def test_validaciones(client):
    h = token(client, "usuario", "Usuario12345")
    # pocas observaciones
    r = client.post("/naive-bayes/analizar", json={"caracteristicas": [[1.0], [2.0]], "etiquetas": ["a", "b"]}, headers=h)
    assert r.status_code == 422 and "insuficiente" in r.json()["errores"][0]["detalle"]
    # longitudes distintas
    b = iris_body(); b["etiquetas"] = b["etiquetas"][:-1]
    assert client.post("/naive-bayes/analizar", json=b, headers=h).status_code == 422
    # una sola clase
    b = iris_body(); b["etiquetas"] = ["x"] * 150
    assert client.post("/naive-bayes/analizar", json=b, headers=h).status_code == 422
    # filas irregulares / tipo incorrecto
    b = iris_body(); b["caracteristicas"][3] = [1.0]
    assert client.post("/naive-bayes/analizar", json=b, headers=h).status_code == 422
    b = iris_body(); b["caracteristicas"][3][0] = "abc"
    assert client.post("/naive-bayes/analizar", json=b, headers=h).status_code == 422
    # rango fuera de límites
    assert client.post("/naive-bayes/analizar", json=iris_body(proporcion_prueba=0.9), headers=h).status_code == 422
    # campo obligatorio
    assert client.post("/naive-bayes/analizar", json={}, headers=h).status_code == 422


def test_registro_y_gestion_usuarios(client):
    r = client.post("/register", json={"username": "nuevo_1", "password": "claveSegura1"})
    assert r.status_code == 201 and r.json()["resultados"]["rol"] == "usuario"
    assert client.post("/register", json={"username": "nuevo_1", "password": "claveSegura1"}).status_code == 409
    assert client.post("/register", json={"username": "a b", "password": "claveSegura1"}).status_code == 422
    ha = token(client, "admin", "Admin12345")
    uid = r.json()["resultados"]["id"]
    assert client.put(f"/users/{uid}", json={"rol": "admin"}, headers=ha).json()["resultados"]["rol"] == "admin"
    assert client.delete(f"/users/{uid}", headers=ha).status_code == 200
    assert client.delete(f"/users/{uid}", headers=ha).status_code == 404


def test_interfaz_y_docs(client):
    assert client.get("/").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/health").json()["estado"] == "success"
    assert client.get("/no-existe").json()["estado"] == "error"
