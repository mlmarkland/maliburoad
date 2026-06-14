from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    canonical_url: str = "https://montgomerymarkland.com"
    aws_region: str = "us-east-1"
    events_table: str = "maliburoad-events"
    creative_jobs_table: str = "maliburoad-creative-jobs"
    placement_bundles_table: str = "maliburoad-placement-bundles"
    creative_source_bucket: str = ""
    creative_derived_bucket: str = ""
    platforms_path: str = "platforms.json"
    cors_origins: str = "*"
    use_dynamodb: bool = False
    validate_source_assets: bool = False
    placement_mode: str = "stub"
    ses_from_email: str = ""
    ses_reply_to: str = ""
    ses_recipients: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    x_bearer_token: str = ""


settings = Settings()