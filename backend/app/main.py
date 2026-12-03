from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import logging
import secrets

from starlette.middleware.sessions import SessionMiddleware

from app.api import public, router
from app.auth import router as auth_router
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.sources import seed_sources


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_sources(db)
    yield


app = FastAPI(title="LAIAS Radar", version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
settings = get_settings()
secret = settings.session_secret
if not secret:
    # Sem SESSION_SECRET as sessões caem a cada reinício. Em produção, defina no .env.
    logging.getLogger("laias").warning("SESSION_SECRET vazio: usando chave temporária.")
    secret = secrets.token_urlsafe(32)
app.add_middleware(SessionMiddleware, secret_key=secret, session_cookie="laias_session", same_site="lax",
                   https_only=settings.public_url.startswith("https://"), max_age=14 * 24 * 3600)
app.include_router(public)
app.include_router(auth_router)
app.include_router(router)
