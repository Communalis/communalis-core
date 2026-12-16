from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Communalis"
    environment: str = "development"
    api_prefix: str = "/v1"
    database_url: str = "sqlite:///./data/communalis.db"

    model_config = SettingsConfigDict(
        env_prefix="COMMUNALIS_",
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
