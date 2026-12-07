"""A API servindo as telas (app/web.py), como no servidor."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import mount_frontend


def _app(tmp_path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>radar</html>", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "assets" / "app-123.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path.parent / "segredo.txt").write_text("não pode sair", encoding="utf-8")
    app = FastAPI()

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    mount_frontend(app, str(tmp_path))
    return TestClient(app)


def test_serves_index_assets_and_spa_routes(tmp_path):
    c = _app(tmp_path)
    assert c.get("/").text == "<html>radar</html>"
    assert c.get("/").headers["cache-control"] == "no-cache"
    assert c.get("/qualquer/rota").text == "<html>radar</html>"  # navegação do React
    assert c.get("/favicon.svg").text == "<svg/>"
    assert c.get("/assets/app-123.js").text == "console.log(1)"
    assert c.get("/api/ping").json() == {"ok": True}


def test_unknown_api_route_is_404_not_index(tmp_path):
    c = _app(tmp_path)
    r = c.get("/api/nao-existe")
    assert r.status_code == 404
    assert "radar" not in r.text


def test_does_not_serve_files_outside_the_build(tmp_path):
    c = _app(tmp_path)
    for path in ("/../segredo.txt", "/%2e%2e/segredo.txt", "/..%2fsegredo.txt"):
        assert "não pode sair" not in c.get(path).text


def test_disabled_when_static_dir_is_empty():
    app = FastAPI()
    mount_frontend(app, "")
    assert TestClient(app).get("/").status_code == 404


def test_database_url_as_neon_shows_it_uses_psycopg():
    from app.config import Settings

    neon = "postgresql://u:p@ep-x.us-east-1.aws.neon.tech/radar?sslmode=require"
    assert Settings(database_url=neon).database_url.startswith("postgresql+psycopg://u:p@ep-x")
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
