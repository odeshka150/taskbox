import hashlib
from datetime import timedelta
from pathlib import Path
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app import database
from app.auth.models import AuthSession
from app.main import app

DEMO = "LocalOnly-" + "case123"


@pytest.fixture
def api(tmp_path, monkeypatch):
    file = tmp_path / "taskbox.db"
    engine = database.create_engine(f"sqlite:///{file}", connect_args={"check_same_thread": False})
    database.event.listen(engine, "connect", database.enable_foreign_keys)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr("app.main.engine", engine)
    monkeypatch.setattr(database, "SessionLocal", database.sessionmaker(bind=engine, expire_on_commit=False))
    return file


@pytest.fixture
def client(api):
    with TestClient(app) as c:
        yield c


def register(c, name="student_a", password=DEMO):
    return c.post("/api/users/register", json={"username": name, "password": password})


def login(c, name="student_a", password=DEMO):
    return c.post("/api/auth/login", json={"username": name, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def owner(client):
    user = register(client).json()
    token = login(client).json()["access_token"]
    return user, token


def test_01_first_start(api):
    assert not api.exists()
    with TestClient(app) as c:
        assert c.get("/api/health").json() == {"status": "ok"}
        assert c.get("/api/health").status_code == 200
    with sqlite3.connect(api) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables - {"sqlite_sequence"} == {"users", "tasks", "auth_sessions"}
    with database.engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


def test_02_register_two(client, api):
    a, b = register(client), register(client, "student_b")
    assert a.status_code == b.status_code == 201
    assert a.json()["id"] != b.json()["id"]
    assert a.json()["created_at"].endswith("Z")
    assert set(a.json()) == {"id", "username", "created_at"}
    with sqlite3.connect(api) as db:
        hashes = [row[0] for row in db.execute("SELECT password_hash FROM users")]
    assert len(set(hashes)) == 2 and all(h.startswith("$argon2id$") and DEMO not in h for h in hashes)


def test_03_duplicate_name(client, api):
    assert register(client).status_code == 201
    assert register(client).status_code == 409
    with sqlite3.connect(api) as db:
        assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_04_invalid_credentials(client, api):
    register(client)
    a, b = login(client, password="incorrect"), login(client, "missing")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() and a.headers["www-authenticate"] == "Bearer"
    with sqlite3.connect(api) as db:
        assert db.execute("SELECT count(*) FROM auth_sessions").fetchone()[0] == 0


def test_05_login_cookie_and_storage(client):
    assert register(client).status_code == 201
    r = login(client)
    data = r.json()
    token = data["access_token"]
    assert r.status_code == 200 and data["token_type"] == "bearer" and data["expires_in"] == 86400
    cookie = r.headers["set-cookie"]
    assert r.cookies["access_token"] == token
    assert all(v in cookie.lower() for v in ("httponly", "samesite=lax", "max-age=86400", "path=/"))
    with TestClient(app, base_url="https://testserver") as https:
        assert "secure" in login(https).headers["set-cookie"].lower()
    with database.SessionLocal() as db:
        records = db.scalars(select(AuthSession)).all()
        assert len(records) == 2
        assert records[0].token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert records[0].expires_at - records[0].created_at == timedelta(hours=24)
        assert records[1].token_hash != records[0].token_hash


def test_06_two_auth_modes(client, owner):
    user, token = owner
    via_cookie = client.get("/api/users/me")
    client.cookies.clear()
    via_bearer = client.get("/api/users/me", headers=bearer(token))
    assert via_cookie.status_code == via_bearer.status_code == 200
    assert via_cookie.json() == via_bearer.json() == user


def test_07_rejected_and_header_priority(client, owner):
    _, token = owner
    for header in ("Bearer invalid", "Basic nope", "Bearer", ""):
        r = client.get("/api/users/me", headers={"Authorization": header})
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    register(client, "student_b")
    second = login(client, "student_b").json()["access_token"]
    assert client.get("/api/users/me", headers=bearer(token)).json()["username"] == "student_a"
    client.cookies.clear()
    assert client.get("/api/users/me").status_code == 401
    with database.SessionLocal() as db:
        record = db.scalar(select(AuthSession).where(AuthSession.token_hash == hashlib.sha256(second.encode()).hexdigest()))
        record.created_at -= timedelta(days=2)
        record.expires_at -= timedelta(days=2)
        db.commit()
    assert client.get("/api/users/me", headers=bearer(second)).status_code == 401


def test_08_rename(client, owner):
    user, _ = owner
    register(client, "student_b")
    task = client.post("/api/tasks", json={"title": "Проверка имени"}).json()
    a = client.patch("/api/users/me", json={"username": "new_name"})
    assert a.status_code == 200 and a.json() == {**user, "username": "new_name"}
    assert client.patch("/api/users/me", json={"username": "new_name"}).status_code == 200
    assert client.patch("/api/users/me", json={"username": "student_b"}).status_code == 409
    assert client.get(f"/api/tasks/{task['id']}").json()["user_id"] == user["id"]


def test_09_create_defaults(client, owner):
    user, _ = owner
    r = client.post("/api/tasks", json={"title": "  Оформить отчёт  "})
    assert r.status_code == 201
    t = r.json()
    assert t["user_id"] == user["id"] and t["title"] == "Оформить отчёт"
    assert (t["status"], t["priority"], t["description"], t["due_date"]) == ("pending", "medium", None, None)
    assert t["created_at"] == t["updated_at"] and t["created_at"].endswith("Z")


def test_10_partial_update(client, owner):
    task = client.post("/api/tasks", json={"title": "Проверить проект", "description": "На ноутбуке", "due_date": "2026-12-01"}).json()
    path = f"/api/tasks/{task['id']}"
    r = client.patch(path, json={"status": "completed", "description": None, "due_date": None})
    assert r.status_code == 200
    updated = r.json()
    assert updated["updated_at"] > task["updated_at"]
    assert updated == {**task, "description": None, "due_date": None, "status": "completed", "updated_at": updated["updated_at"]}
    assert client.patch(path, json={"status": "in_progress"}).json()["status"] == "in_progress"


def test_11_query(client, owner):
    _, token = owner
    a = client.post("/api/tasks", json={"title": "Отчёт 1", "priority": "high"}).json()
    b = client.post("/api/tasks", json={"title": "Отчёт 2", "priority": "high"}).json()
    client.post("/api/tasks", json={"title": "Код", "priority": "low", "status": "completed"})
    register(client, "student_b")
    login(client, "student_b")
    client.post("/api/tasks", json={"title": "Чужой Отчёт", "priority": "high"})
    h = bearer(token)
    all_tasks = client.get("/api/tasks", headers=h).json()
    assert all_tasks["total"] == 3 and all_tasks["limit"] == 20
    assert client.get("/api/tasks?priority=high", headers=h).json()["total"] == 2
    assert client.get("/api/tasks?status=completed", headers=h).json()["total"] == 1
    assert client.get("/api/tasks", params={"search": "Отчёт"}, headers=h).json()["total"] == 2
    params = {"search": " Отчёт ", "priority": "high", "status": "pending", "limit": 1, "offset": 1}
    r = client.get("/api/tasks", params=params, headers=h)
    assert r.status_code == 200 and r.json() == {"items": [a], "total": 2, "limit": 1, "offset": 1}
    params["offset"] = 0
    assert client.get("/api/tasks", params=params, headers=h).json()["items"] == [b]
    params["offset"] = 99999
    assert client.get("/api/tasks", params=params, headers=h).json()["items"] == []
    assert client.get("/api/tasks", params={"search": "%"}, headers=h).json()["total"] == 0


def test_12_owner_isolation(client, owner):
    _, token = owner
    task = client.post("/api/tasks", json={"title": "Личная задача"}).json()
    path = f"/api/tasks/{task['id']}"
    register(client, "student_b")
    login(client, "student_b")
    g, p, d = client.get(path), client.patch(path, json={"title": "Другая строка"}), client.delete(path)
    assert g.status_code == p.status_code == d.status_code == 404
    assert g.json() == p.json() == d.json() == client.get("/api/tasks/99999").json()
    assert client.get(path, headers=bearer(token)).json() == task


def test_13_validation_and_no_echo(client, owner):
    task = client.post("/api/tasks", json={"title": "Исходная"}).json()
    path = f"/api/tasks/{task['id']}"
    for data in ({}, {"title": "  "}, {"status": "done"}, {"priority": "urgent"}, {"title": None},
                 {"due_date": "2026-02-31"}, {"title": "x"*151}, {"description": "x"*2001}, {"user_id": 9}, {"id": 5}):
        assert client.patch(path, json=data).status_code == 422
    for key in ("id", "user_id", "updated_at", "created_at"):
        assert client.post("/api/tasks", json={"title": "x", key: 9}).status_code == 422
    for p in ("limit=0", "limit=101", "offset=-1", "status=done", "priority=urgent", "search=%20", "search="+("x"*151)):
        assert client.get("/api/tasks?" + p).status_code == 422
    assert client.get("/api/tasks/0").status_code == 422
    r = register(client, "Bad#", "SECRET")
    assert r.status_code == 422 and "SECRET" not in r.text and "Bad#" not in r.text
    r = client.post("/api/tasks", json={"title": "x"*150, "description": "x"*2000, "due_date": "2020-01-01"})
    assert r.status_code == 201
    assert client.get(path).json() == task


def test_14_delete(client, owner):
    t = client.post("/api/tasks", json={"title": "Удалить"}).json()
    path = f"/api/tasks/{t['id']}"
    r = client.delete(path)
    assert r.status_code == 204 and not r.content
    assert client.get(path).status_code == client.delete(path).status_code == 404


def test_15_restart(api):
    with TestClient(app) as c:
        user = register(c).json()
        token = login(c).json()["access_token"]
        task = c.post("/api/tasks", json={"title": "Сохранить"}).json()
    with TestClient(app) as c:
        assert c.get("/api/users/me", headers=bearer(token)).json() == user
        assert c.get(f"/api/tasks/{task['id']}", headers=bearer(token)).json() == task


def test_16_logout_one_session(client, owner):
    _, first = owner
    second = login(client).json()["access_token"]
    r = client.post("/api/auth/logout", headers=bearer(first))
    assert r.status_code == 204 and not r.content and "max-age=0" in r.headers["set-cookie"].lower()
    assert client.get("/api/users/me", headers=bearer(first)).status_code == 401
    client.cookies.set("access_token", first)
    assert client.get("/api/users/me").status_code == 401
    assert client.get("/api/users/me", headers=bearer(second)).status_code == 200


def test_17_structure_and_openapi(client):
    root = Path(__file__).resolve().parents[1]
    expected_files = {"app/database.py", "app/main.py", "app/auth/dependencies.py", "README.md", "requirements.txt", ".gitignore"}
    expected_files.update(f"app/{module}/{name}.py" for module in ("users","auth","tasks") for name in ("models","schemas","service","router"))
    assert all((root / p).is_file() for p in expected_files)
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert sum(len(items) for items in schema["paths"].values()) == 11
    assert schema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    assert schema["components"]["securitySchemes"]["CookieAuth"]["name"] == "access_token"
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            if path not in {"/api/health", "/api/users/register", "/api/auth/login"}:
                assert operation["security"] == [{"BearerAuth": []}, {"CookieAuth": []}]
    assert set(schema["components"]["schemas"]["UserResponse"]["properties"]) == {"id","username","created_at"}
    assert all("taskbox.db" in (root / f).read_text(encoding="utf-8") for f in (".gitignore", "README.md"))
