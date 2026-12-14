from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.base import RawItem
from app.auth import User, require_user
from app.db import Base, get_db
from app.main import app
from app.models import iso_week
from app.services import build_item

ADMIN = User("diretor@liga.org", "Diretor", None, True)


@pytest.fixture(autouse=True)
def offline_ai(monkeypatch):
    """Os testes nunca chamam a IA de verdade, mesmo com AI_PROVIDER=gemini no .env de quem roda."""
    from app.config import get_settings

    monkeypatch.setenv("AI_PROVIDER", "heuristico")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    from app import models  # noqa: F401

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture()
def client(session_factory):
    def override():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[require_user] = lambda: ADMIN  # testes de login ficam em test_auth.py
    yield TestClient(app)  # sem "with": não dispara o lifespan (que usaria o Postgres)
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded(session_factory):
    now = datetime.now(UTC)
    old = now - timedelta(weeks=2)
    rows = [
        ("1", "Deep learning for chest CT imaging, external validation in 900 patients",
         "Radiology imaging study. External validation on independent cohort of 900 patients.", now),
        ("2", "Large language model chatbot for clinicians", "Large language model evaluation, prospective.", now),
        ("3", "Heart failure prediction", "Cardiology model for heart failure.", now),
        ("4", "Old oncology study", "Cancer tumor detection.", old),
    ]
    with session_factory() as s:
        for sid, title, abstract, when in rows:
            raw = RawItem("pubmed", sid, f"https://x/{sid}", title, abstract, [], "J Test", when.date())
            s.add(build_item(raw, when))
        s.commit()
    return {"current": iso_week(now), "old": iso_week(old)}
