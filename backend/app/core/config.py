"""App settings.

All settings come from environment variables (or a `.env` file in backend/).
This keeps secrets and machine-specific values (like the database password)
out of the source code. See `.env.example` for the full list.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/smartorder"

    # Comma separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Fill the demo catalogue automatically the first time the API starts.
    seed_on_startup: bool = True

    # There is no login yet, so every request belongs to this demo user.
    demo_user_id: str = "demo-user"

    # Catalogue matching: a product is picked automatically only when its
    # score is at least `match_auto_accept_score` AND it beats the runner-up
    # by `match_min_margin` points. Otherwise the user must choose.
    match_auto_accept_score: float = 85.0
    match_min_margin: float = 8.0
    match_candidate_min_score: float = 65.0
    match_max_candidates: int = 4

    max_text_length: int = 4000

    # Empty = no MaalHub connection. Orders are confirmed locally only.
    maalhub_api_base_url: str = ""
    maalhub_api_token: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
