from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    canonical_url: str = "https://montgomerymarkland.com"
    aws_region: str = "us-east-1"
    events_table: str = "maliburoad-events"
    platforms_path: str = "platforms.json"
    cors_origins: str = "*"
    use_dynamodb: bool = False


settings = Settings()