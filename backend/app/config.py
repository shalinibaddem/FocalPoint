from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Starr Health Claims Copilot"
    database_url: str = "sqlite:///./data/claims.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_root: str = "./data/uploads"
    eval_hook_enabled: bool = True
    soap_endpoint: str = "http://d1zpa9eaxy19y4.cloudfront.net/core"
    soap_username: str = ""
    soap_password: str = ""
    workbench_api_key: str = ""
    officer_api_keys_json: str = "{}"
    infrastructure_cost_inr_per_hour: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
