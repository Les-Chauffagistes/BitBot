from typing import Literal
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    token: str
    server_port: int = 8085
    environment: Literal["development", "production"] = "development"
    bitcoin_api_url: str
    api_key: str
    support_category_id: int
    force_sync: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    best_diff_channel_id: int
    chauffagistes_role_id: int
    fire_fan_emoji: str

    model_config = {"env_file": ".env", "extra": "allow", "secrets_dir": "/run/secrets"}


settings = Settings()