from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All app config, loaded once from env / .env at import."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- app ----
    app_env: Literal["dev", "test", "prod"] = "dev"
    app_name: str = "Felpesa"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    # ---- db ----
    postgres_user: str
    postgres_password: str
    postgres_db: str
    # When running inside docker compose, host is "db"; on host machine it's "localhost".
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # ---- redis ----
    redis_url: str = "redis://localhost:6379/0"

    # ---- auth ----
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_ttl_min: int = 15
    refresh_token_ttl_days: int = 7

    # ---- rate limiting / fraud ----
    rate_limit_transfers_per_min: int = 5
    rate_limit_auth_per_min: int = 10
    require_pin: bool = True
    pin_pepper: str = "dev-pin-pepper-change-me-in-prod-env"
    mock_autocomplete: bool = False  # dev only: fake a paid callback
    recon_interval_seconds: int = 300  # 0 = scheduler off
    payment_provider: str = "daraja"
    withdrawal_mode: str = "simulated"  # simulated | provider
    fraud_amount_threshold: int = 50_000
    fraud_rapid_window_seconds: int = 60
    fraud_rapid_max_transfers: int = 3
    fraud_flag_score: int = 40
    withdrawal_rate_limit_per_min: int = 3
    withdrawal_daily_limit: int = 150_000  # KES per user per Nairobi day, 0 = off
    withdrawal_rate_limit_per_min: int = 3
    withdrawal_daily_limit: int = 150_000  # KES per user per Nairobi day, 0 = off

    # ---- daraja (sandbox only) ----
    mpesa_env: str = "sandbox"
    mpesa_consumer_key: str = ""
    mpesa_consumer_secret: str = ""
    mpesa_shortcode: str = "174379"
    mpesa_passkey: str = ""
    mpesa_callback_base_url: str = ""
    mpesa_callback_secret: str = ""

    def _weak_jwt(self) -> bool:
        s = self.jwt_secret.lower()
        words = ("change-me", "changeme", "change_me", "example", "placeholder",
                 "your-secret", "replace-me", "replace_me", "secret-key", "not-a-secret")
        return len(set(self.jwt_secret)) < 12 or any(w in s for w in words)

    @model_validator(mode="after")
    def _prod_guard(self):
        if self.app_env != "prod":
            return self
        bad = []
        if self.postgres_password in {"", "felpesa_dev", "password", "postgres"}:
            bad.append("POSTGRES_PASSWORD is empty or a known default")
        if self._weak_jwt():
            bad.append("JWT_SECRET looks like a placeholder or has too little variety")
        if len(self.pin_pepper) < 32 or self.pin_pepper.startswith("dev-"):
            bad.append("PIN_PEPPER must be a secret of 32+ characters")
        if not self.require_pin:
            bad.append("REQUIRE_PIN must be true")
        if self.withdrawal_mode == "simulated":
            bad.append("WITHDRAWAL_MODE=simulated is not allowed")
        if self.payment_provider == "mock":
            bad.append("PAYMENT_PROVIDER=mock is not allowed")
        if bad:
            raise ValueError("Unsafe production config: " + "; ".join(bad))
        return self

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
