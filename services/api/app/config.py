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
    cors_origins: str = (
        "https://www.montgomerymarkland.com;"
        "https://montgomerymarkland.com;"
        "https://ops.montgomerymarkland.com;"
        "http://localhost:3000;"
        "http://localhost:3001"
    )
    use_dynamodb: bool = False
    validate_source_assets: bool = False
    placement_mode: str = "stub"
    place_workflow_mode: str = "sync"
    place_workflow_arn: str = ""
    place_workflow_lambda_arn: str = ""
    ses_from_email: str = ""
    ses_reply_to: str = ""
    ses_recipients: str = ""
    ses_region: str = "us-east-1"
    ses_cross_account_role_arn: str = ""
    harness_inbox_s3_uri: str = ""  # HARNESS_INBOX_S3_URI — canonical inbox mirror (no local harness path)
    corporate_event_bus: str = "markland-corporate-events"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    x_api_key: str = ""
    x_api_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""
    x_bearer_token: str = ""
    fan_jobs_table: str = "maliburoad-fan-jobs"
    fan_derived_bucket: str = ""
    fan_data_dir: str = "data"
    fan_rate_limit_per_hour: int = 50
    api_public_url: str = ""
    fan_extract_mode: str = "auto"
    fan_preview_clip_mode: str = "auto"
    fan_extract_lambda: str = ""
    mezzanine_source_key: str = "fan/film/source/MalibuRoad_MotionPicture.mp4"
    markland_operator_token: str = ""
    operator_token_secret_name: str = "markland/operator/malibu-adapter-token"
    harness_fractalizer_url: str = "https://operator.marklandmakato.one"


settings = Settings()