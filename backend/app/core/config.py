"""Configuração da aplicação, lida de variáveis de ambiente com prefixo MYBAR_ (ou do arquivo .env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

CHAVE_INSEGURA = "dev-inseguro-troque-esta-chave-antes-de-usar-0000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="MYBAR_", extra="ignore")

    ambiente: str = "desenvolvimento"  # desenvolvimento | teste | producao
    database_url: str = "sqlite:///./mybar.db"
    storage_dir: str = "./storage"

    jwt_secret: str = CHAVE_INSEGURA
    jwt_algorithm: str = "HS256"
    access_ttl_min: int = 15
    refresh_ttl_h: int = 12
    refresh_grace_s: int = 20  # reutilização tolerada (várias abas renovando ao mesmo tempo)
    op_token_ttl_s: int = 120

    timezone: str = "America/Fortaleza"
    cookie_secure: bool = False  # True quando servido por HTTPS
    rate_limit_auth: str = "10/minute"
    rate_limit_enabled: bool = True

    seed_demo: bool = False
    admin_email: str = "admin@mybar.local"
    admin_senha: str = "Gestao#2026"
    admin_pin: str = "9071"

    def validar(self) -> None:
        if self.ambiente == "producao" and (self.jwt_secret == CHAVE_INSEGURA or len(self.jwt_secret) < 32):
            raise RuntimeError("Defina MYBAR_JWT_SECRET com pelo menos 32 caracteres aleatórios em produção.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
