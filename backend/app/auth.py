"""Login com Google (OAuth 2.0 + OpenID Connect, fluxo "authorization code" com PKCE).

- /api/auth/login manda a pessoa ao Google; /api/auth/callback recebe o código, troca por tokens
  direto com o Google (servidor-servidor) e lê o perfil verificado.
- Só entra quem estiver na lista (AUTH_ALLOWED_EMAILS / AUTH_ALLOWED_DOMAINS / AUTH_ADMIN_EMAILS).
- A sessão fica num cookie assinado (SESSION_SECRET), httpOnly, SameSite=Lax.
- Administradores (AUTH_ADMIN_EMAILS) também gerenciam as fontes.
"""
import base64
import hashlib
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.config import Settings, get_settings, split_list

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"

router = APIRouter(prefix="/api/auth")


@dataclass(frozen=True)
class User:
    email: str
    name: str
    picture: str | None
    is_admin: bool


LOCAL_USER = User("dev@localhost", "Modo local", None, True)


def google_configured(s: Settings) -> bool:
    return bool(s.google_client_id and s.google_client_secret)


def role_for(email: str, s: Settings) -> str | None:
    """'admin', 'membro' ou None (sem acesso)."""
    email = email.lower()
    if email in split_list(s.auth_admin_emails):
        return "admin"
    domain = email.rsplit("@", 1)[-1]
    if email in split_list(s.auth_allowed_emails) or domain in split_list(s.auth_allowed_domains):
        return "membro"
    return None


def current_user(request: Request) -> User | None:
    s = get_settings()
    if s.auth_disabled:
        return LOCAL_USER
    data = request.session.get("user")
    if not data:
        return None
    # O papel é recalculado a cada requisição: tirar alguém da lista no .env corta o acesso na hora.
    role = role_for(data["email"], s)
    if role is None:
        request.session.clear()
        return None
    return User(data["email"], data.get("name") or data["email"], data.get("picture"), role == "admin")


def require_user(request: Request) -> User:
    user = current_user(request)
    if user is None:
        raise HTTPException(401, "Entre com sua conta Google para usar o Radar.")
    return user


def require_reader(request: Request) -> User | None:
    """Rotas só de leitura: abertas a todos com PUBLIC_READ=true; senão, exigem login."""
    user = current_user(request)
    if user is None and not get_settings().public_read:
        raise HTTPException(401, "Entre com sua conta Google para usar o Radar.")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Só administradores da liga podem mudar as fontes.")
    return user


def _redirect_uri(s: Settings) -> str:
    return f"{s.public_url.rstrip('/')}/api/auth/callback"


def _back(s: Settings, error: str | None = None) -> RedirectResponse:
    url = s.public_url.rstrip("/") + "/" + (f"?login_erro={error}" if error else "")
    return RedirectResponse(url, status_code=303)


@router.get("/me")
def me(request: Request):
    s = get_settings()
    user = current_user(request)
    return {
        "authenticated": user is not None,
        "auth_disabled": s.auth_disabled,
        "login_available": google_configured(s),
        "public_read": s.public_read,
        "user": None if user is None else {
            "email": user.email, "name": user.name, "picture": user.picture, "is_admin": user.is_admin},
    }


@router.get("/login")
def login(request: Request):
    s = get_settings()
    if not google_configured(s):
        return _back(s, "nao_configurado")
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    request.session["oauth"] = {"state": state, "verifier": verifier}
    params = {
        "client_id": s.google_client_id, "redirect_uri": _redirect_uri(s), "response_type": "code",
        "scope": "openid email profile", "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "prompt": "select_account",
    }
    return RedirectResponse(f"{GOOGLE_AUTH}?{urlencode(params)}", status_code=303)


def exchange_code(code: str, verifier: str, s: Settings) -> dict:
    """Troca o código por tokens e devolve o perfil (separado para poder simular nos testes)."""
    with httpx.Client(timeout=15.0) as client:
        r = client.post(GOOGLE_TOKEN, data={
            "code": code, "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "redirect_uri": _redirect_uri(s), "grant_type": "authorization_code", "code_verifier": verifier,
        })
        r.raise_for_status()
        token = r.json()["access_token"]
        r = client.get(GOOGLE_USERINFO, headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        return r.json()


@router.get("/callback")
def callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    s = get_settings()
    saved = request.session.pop("oauth", None)
    if error or not code:
        return _back(s, "cancelado")
    if not saved or not state or not secrets.compare_digest(state, saved["state"]):
        return _back(s, "sessao_expirada")
    try:
        profile = exchange_code(code, saved["verifier"], s)
    except (httpx.HTTPError, KeyError, ValueError):
        return _back(s, "falha_google")
    email = (profile.get("email") or "").lower()
    if not email or not profile.get("email_verified"):
        return _back(s, "email_nao_verificado")
    if role_for(email, s) is None:
        return _back(s, "nao_autorizado")
    request.session.clear()  # nova sessão a cada login
    request.session["user"] = {"email": email, "name": profile.get("name") or email,
                               "picture": profile.get("picture")}
    return _back(s)


@router.post("/logout", status_code=204)
def logout(request: Request):
    request.session.clear()
