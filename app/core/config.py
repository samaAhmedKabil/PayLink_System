from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PayLink API"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://paylink:paylink@localhost:5432/paylink"
    sql_echo: bool = False
    create_schema_on_startup: bool = False
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    basic_daily_limit: str = "5000.00"
    verified_daily_limit: str = "30000.00"
    min_payment_amount: str = "5.00"
    max_payment_amount: str = "10000.00"
    velocity_payment_count: int = 5
    velocity_window_seconds: int = 60
    velocity_block_minutes: int = 10
    biller_timeout_seconds: int = 10
    notification_max_retries: int = 3

    # External mock biller connectivity. The local test suite uses in-process adapters.
    biller_mode: str = "inprocess"  # inprocess | http
    electroco_url: str = "http://electroco:8101"
    aquaco_url: str = "http://aquaco:8102"
    topupnet_url: str = "http://topupnet:8103"
    electroco_signing_secret: str = "dev-electroco-secret-change-me"
    topupnet_callback_url: str = "http://api:8000/api/v1/callbacks/topupnet"
    callback_shared_secret: str = "dev-callback-secret-change-me"

    # Development keys only. Replace them before any non-local deployment.
    admin_api_key: str = "dev-admin-key-change-me"
    support_api_key: str = "dev-support-key-change-me"
    require_api_keys: bool = True

    worker_poll_seconds: float = 5.0
    outbox_batch_size: int = 100

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
