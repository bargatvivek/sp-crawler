from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    kafka_bootstrap_servers: str = "kafka:9092"
    kafka_topic_crawl: str = "sp.documents.crawl"
    kafka_topic_deletes: str = "sp.documents.deletes"
    kafka_topic_notifications: str = "sp.documents.notifications"
    kafka_topic_dlq: str = "sp.documents.dlq"

    redis_url: str = "redis://redis:6379/0"
    postgres_dsn: str = "postgresql://crawler:crawler@postgres:5432/crawler"
    elasticsearch_url: str = "http://elasticsearch:9200"
    qdrant_url: str = "http://qdrant:6333"
    openai_api_key: str = ""

    graph_base_url: str = "https://graph.microsoft.com/v1.0"
    graph_timeout_seconds: int = 60
    graph_access_token: str = ""

    upload_staging_dir: str = "/tmp/upload_staging"
    chunk_bytes: int = 524288
    webhook_client_state_secret: str = "replace-me"
    webhook_notification_url: str = "https://crawler.co/api/webhooks/sharepoint"
