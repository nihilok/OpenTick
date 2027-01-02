from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    allow_public_signup: bool = False
    enable_multi_household_admin: bool = False
    database_url: str = "postgresql+psycopg://opentick:opentick@localhost:5432/opentick"
    cors_origins: str = "http://localhost:5173,https://localhost,capacitor://localhost"
    session_ttl_hours: int = 720
    gcal_client_id: str = ""
    gcal_client_secret: str = ""
    ms_todo_client_id: str = ""
    ms_todo_client_secret: str = ""
    ms_todo_tenant: str = "common"
    skylight_enabled: bool = False
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@localhost"
    opentick_encryption_key: str = ""
    opentick_public_url: str = ""
    opentick_oauth_client_id: str = ""
    opentick_oauth_client_secret: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
