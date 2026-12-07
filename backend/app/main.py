from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import logging
import secrets

from starlette.middleware.sessions import SessionMiddleware

from app.api import public, reading, router
from app.auth import router as auth_router
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.sources import seed_sources
from app.web import mount_frontend


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_sources(db)
    yield


settings = get_settings()
if settings.is_production:
    # Proteções contra um .env de desenvolvimento esquecido no servidor.
    if settings.auth_disabled:
        raise RuntimeError("AUTH_DISABLED=true com PUBLIC_URL https: o Radar ficaria aberto na internet.")
    if not settings.session_secret:
        raise RuntimeError("SESSION_SECRET vazio: defina no .env do servidor.")

app = FastAPI(title="LAIAS Radar", version="0.3.0", lifespan=lifespan,
              # no servidor, a documentação interativa da API não fica pública
              docs_url=None if settings.is_production else "/docs",
              redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
secret = settings.session_secret
if not secret:
    # Sem SESSION_SECRET as sessões caem a cada reinício. Em produção, defina no .env.
    logging.getLogger("laias").warning("SESSION_SECRET vazio: usando chave temporária.")
    secret = secrets.token_urlsafe(32)
app.add_middleware(SessionMiddleware, secret_key=secret, session_cookie="laias_session", same_site="lax",
                   https_only=settings.is_production, max_age=14 * 24 * 3600)
app.include_router(public)
app.include_router(reading)
app.include_router(auth_router)
app.include_router(router)
mount_frontend(app, settings.static_dir)  # por último: o que não é /api vira tela
