from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env na raiz do projeto (como diz o README) ou na pasta backend/.
    model_config = SettingsConfigDict(
        env_file=(Path(__file__).resolve().parents[2] / ".env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://laias:laias@localhost:5433/laias_radar"
    ncbi_api_key: str = ""
    ai_provider: str = "heuristico"  # "heuristico" (sem rede) ou "gemini" (docs/ia.md)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    anthropic_api_key: str = ""  # reservado para uma futura versão paga
    cors_origins: str = "http://localhost:5173"
    static_dir: str = ""  # pasta do build do frontend; no servidor a API também serve as telas (app/web.py)

    # Login com Google (OAuth 2.0 / OpenID Connect)
    public_url: str = "http://localhost:5173"  # onde o usuário abre o Radar; o retorno do Google volta para cá
    google_client_id: str = ""
    google_client_secret: str = ""
    session_secret: str = ""  # assina o cookie de sessão; obrigatório em produção
    auth_admin_emails: str = ""  # podem gerenciar fontes
    auth_allowed_emails: str = ""  # podem usar o Radar
    auth_allowed_domains: str = ""  # ex.: faculdade.edu.br (qualquer e-mail do domínio)
    auth_disabled: bool = False  # só para desenvolvimento local, sem Google configurado
    # Leitura aberta: qualquer pessoa vê os destaques e resumos sem login (decisão da liga, 07/12/2026).
    # Varrer, gerar rascunhos e mexer em fontes continuam exigindo login. False fecha tudo atrás do login.
    public_read: bool = True

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, url: str) -> str:
        """Aceita o endereço como o Neon/Render mostram (postgresql://...) e usa o driver psycopg 3."""
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def is_production(self) -> bool:
        """Servidor na internet: o Radar é aberto por https."""
        return self.public_url.startswith("https://")

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def split_list(value: str) -> set[str]:
    return {v.strip().lower() for v in value.split(",") if v.strip()}
