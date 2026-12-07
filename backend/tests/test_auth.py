from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import get_db
from app.main import app

PROFILE = {"email": "Diretor@Liga.org", "email_verified": True, "name": "Diretor", "picture": "https://p/x.jpg"}


@pytest.fixture()
def anon(session_factory, monkeypatch):
    """Cliente sem login simulado, com Google 'configurado'."""
    def override():
        with session_factory() as s:
            yield s

    settings = Settings(google_client_id="cid", google_client_secret="sec", public_url="http://testserver",
                        auth_admin_emails="diretor@liga.org", auth_allowed_domains="liga.org", auth_disabled=False,
                        public_read=False)
    monkeypatch.setattr("app.auth.get_settings", lambda: settings)
    app.dependency_overrides[get_db] = override
    yield TestClient(app, follow_redirects=False), settings
    app.dependency_overrides.clear()


def _login(client, monkeypatch, profile=PROFILE, state=None):
    r = client.get("/api/auth/login")
    assert r.status_code == 303
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert r.headers["location"].startswith("https://accounts.google.com/")
    assert q["code_challenge_method"] == ["S256"] and q["redirect_uri"] == ["http://testserver/api/auth/callback"]
    monkeypatch.setattr("app.auth.exchange_code", lambda code, verifier, s: profile)
    return client.get("/api/auth/callback", params={"code": "c", "state": state or q["state"][0]})


def test_api_requires_login_but_health_is_public(anon):
    client, _ = anon
    assert client.get("/api/health").status_code == 200
    r = client.get("/api/items")
    assert r.status_code == 401 and "Google" in r.json()["detail"]
    me = client.get("/api/auth/me").json()
    assert me == {"authenticated": False, "auth_disabled": False, "login_available": True, "public_read": False,
                  "user": None}


def test_full_login_admin_then_logout(anon, monkeypatch):
    client, _ = anon
    r = _login(client, monkeypatch)
    assert r.status_code == 303 and r.headers["location"] == "http://testserver/"
    me = client.get("/api/auth/me").json()
    assert me["authenticated"] and me["user"]["email"] == "diretor@liga.org" and me["user"]["is_admin"]
    assert client.get("/api/items").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/items").status_code == 401


def test_member_by_domain_cannot_manage_sources(anon, monkeypatch):
    client, _ = anon
    _login(client, monkeypatch, {**PROFILE, "email": "aluna@liga.org"})
    me = client.get("/api/auth/me").json()
    assert me["authenticated"] and not me["user"]["is_admin"]
    assert client.get("/api/sources").status_code == 200
    r = client.post("/api/sources/test", json={"type": "google_news", "address": "ia saúde"})
    assert r.status_code == 403 and "administradores" in r.json()["detail"]


@pytest.mark.parametrize("profile,state,error", [
    ({**PROFILE, "email": "estranho@gmail.com"}, None, "nao_autorizado"),
    ({**PROFILE, "email_verified": False}, None, "email_nao_verificado"),
    (PROFILE, "estado-forjado", "sessao_expirada"),
])
def test_login_rejections(anon, monkeypatch, profile, state, error):
    client, _ = anon
    r = _login(client, monkeypatch, profile, state)
    assert r.headers["location"].endswith(f"?login_erro={error}")
    assert client.get("/api/auth/me").json()["authenticated"] is False


def test_removing_from_allowlist_cuts_access(anon, monkeypatch):
    client, settings = anon
    _login(client, monkeypatch, {**PROFILE, "email": "aluna@liga.org"})
    assert client.get("/api/items").status_code == 200
    monkeypatch.setattr("app.auth.get_settings", lambda: settings.model_copy(update={"auth_allowed_domains": ""}))
    assert client.get("/api/items").status_code == 401


def test_not_configured_and_local_mode(anon, monkeypatch):
    client, settings = anon
    monkeypatch.setattr("app.auth.get_settings", lambda: settings.model_copy(update={"google_client_id": ""}))
    assert client.get("/api/auth/login").headers["location"].endswith("?login_erro=nao_configurado")
    monkeypatch.setattr("app.auth.get_settings", lambda: settings.model_copy(update={"auth_disabled": True}))
    me = client.get("/api/auth/me").json()
    assert me["authenticated"] and me["auth_disabled"] and me["user"]["is_admin"]


def test_public_read_opens_only_reading(anon, monkeypatch, session_factory):
    from app.models import CollectionRun, Source
    client, settings = anon
    monkeypatch.setattr("app.auth.get_settings", lambda: settings.model_copy(update={"public_read": True}))
    with session_factory() as s:
        s.add(Source(id="f1", name="Fonte", type="rss", kind="noticia", url="https://f/rss"))
        s.add(CollectionRun(source="f1", status="erro", error="detalhe interno do erro"))
        s.commit()
    assert client.get("/api/auth/me").json()["public_read"] is True
    for path in ("/api/items", "/api/themes", "/api/ai/status", "/api/sources"):
        assert client.get(path).status_code == 200, path
    src = client.get("/api/sources").json()[0]
    assert src["last_status"] == "erro" and src["last_error"] is None  # erro técnico só para quem entrou
    # Ações e rascunhos continuam atrás do login.
    assert client.post("/api/scan", json={}).status_code == 401
    assert client.get("/api/drafts").status_code == 401
    assert client.post("/api/items/1/drafts", json={"kind": "blog"}).status_code == 401
    assert client.get("/api/runs").status_code == 401
    assert client.post("/api/sources/test", json={"type": "google_news", "address": "x"}).status_code == 401
    # Quem entra vê o erro técnico.
    _login(client, monkeypatch, {**PROFILE, "email": "aluna@liga.org"})
    assert client.get("/api/sources").json()[0]["last_error"] == "detalhe interno do erro"
