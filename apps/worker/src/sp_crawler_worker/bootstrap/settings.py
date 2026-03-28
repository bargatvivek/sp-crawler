from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    worker_id: str = "worker-1"
    worker_max_concurrent: int = 10

    kafka_bootstrap_servers: str = "kafka:9092"
    kafka_topic_crawl: str = "sp.documents.crawl"
    kafka_topic_dlq: str = "sp.documents.dlq"
    kafka_consumer_group: str = "sp-crawlers"
    redis_url: str = "redis://redis:6379/0"
    postgres_dsn: str = "postgresql://crawler:crawler@postgres:5432/crawler"
    elasticsearch_url: str = "http://elasticsearch:9200"
    qdrant_url: str = "http://qdrant:6333"

    graph_base_url: str = "https://graph.microsoft.com/v1.0"
    graph_access_token: str = ""
    graph_timeout_seconds: int = 60

    chunk_bytes: int = 524288
    upload_staging_dir: str = "/tmp/upload_staging"
