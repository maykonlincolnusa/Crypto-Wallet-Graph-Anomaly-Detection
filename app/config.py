from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    neo4j_uri: str = Field(default="bolt://localhost:7687", alias="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
    neo4j_password: str = Field(default="neo4j_password", alias="NEO4J_PASSWORD")

    kafka_bootstrap_servers: str = Field(default="localhost:9092", alias="KAFKA_BOOTSTRAP_SERVERS")
    kafka_input_topic: str = Field(default="wallet-transactions", alias="KAFKA_INPUT_TOPIC")
    kafka_alert_topic: str = Field(default="wallet-alerts", alias="KAFKA_ALERT_TOPIC")
    kafka_consumer_group: str = Field(default="wallet-anomaly-detector", alias="KAFKA_CONSUMER_GROUP")

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str = Field(default="", alias="TELEGRAM_CHAT_ID")
    slack_webhook_url: str = Field(default="", alias="SLACK_WEBHOOK_URL")

    alert_threshold: float = Field(default=0.70, alias="ALERT_THRESHOLD")
    rule_weight: float = Field(default=0.35, alias="RULE_WEIGHT")
    model_weight: float = Field(default=0.65, alias="MODEL_WEIGHT")
    rolling_window_minutes: int = Field(default=30, alias="ROLLING_WINDOW_MINUTES")
