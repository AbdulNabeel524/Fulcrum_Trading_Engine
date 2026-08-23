from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Fulcrum"
    environment: str = "local"
    database_url: str = Field(
        default="mysql+pymysql://trader:trader@localhost:3306/trading_engine"
    )
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_enabled: bool = True
    kafka_topic_orders: str = "trading.orders"
    kafka_topic_trades: str = "trading.trades"
    kafka_topic_portfolios: str = "trading.portfolios"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

