
from functools import lru_cache

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)
from sqlalchemy.engine import URL

from typing import Literal
from pydantic import SecretStr, Field

class Settings(BaseSettings):

    app_name: str = "IncidentHub AI"

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_database: str
    mysql_user: str
    mysql_password: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def database_url(self) -> URL:

        return URL.create(
            drivername="mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database
        )

    jwt_secret_key: SecretStr = Field(min_length=32)

    jwt_algorithm: Literal["HS256"] = "HS256"

    jwt_access_token_expire_minutes: int = Field(
        default=15,
        ge=1,
        le=60
    )

    jwt_issuer: str = "incidenthub-ai"

    jwt_audience: str = "incidenthub-api"
    jwt_refresh_token_expire_days: int = Field(
        default=7,
        ge=1,
        le=30
    )

    cors_allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ]

    # Apache Kafka configuration
    kafka_bootstrap_servers: str = Field(
        default="localhost:9092",
        min_length=1,
    )
    kafka_client_id: str = Field(
        default="incidenthub-ai",
        min_length=1,
    )
    kafka_learning_topic: str = Field(
        default="incidenthub.learning.v1",
        min_length=1,
    )
    kafka_metadata_timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        le=30,
        allow_inf_nan=False,
    )

    # Kafka producer configuration
    kafka_producer_acks: Literal["all"] = "all"
    kafka_producer_enable_idempotence: bool = True
    kafka_producer_compression_type: Literal[
        "none", "gzip", "snappy", "lz4", "zstd"
    ] = "lz4"
    kafka_producer_linger_ms: int = Field(
        default=5,
        ge=0,
        le=1000,
    )
    kafka_producer_batch_size: int = Field(
        default=32768,
        gt=0,
    )
    kafka_producer_delivery_timeout_ms: int = Field(
        default=30000,
        gt=0,
    )
    kafka_producer_request_timeout_ms: int = Field(
        default=10000,
        gt=0,
    )
    kafka_producer_flush_timeout_seconds: float = Field(
        default=35.0,
        gt=0,
        le=120,
        allow_inf_nan=False,
    )
    
    # Kafka consumer configuration
    kafka_consumer_group_id: str = Field(
        default="incidenthub-learning-consumer-v1",
        min_length=1,
    )
    kafka_consumer_auto_offset_reset: Literal[
        "earliest",
        "latest",
        "error",
    ] = "earliest"
    kafka_consumer_poll_timeout_seconds: float = Field(
        default=1.0,
        gt=0,
        le=10,
        allow_inf_nan=False,
    )
    kafka_consumer_session_timeout_ms: int = Field(
        default=45000,
        gt=0,
    )
    kafka_consumer_heartbeat_interval_ms: int = Field(
        default=3000,
        gt=0,
    )
    kafka_consumer_max_poll_interval_ms: int = Field(
        default=300000,
        gt=0,
    )
    
    # Incident lifecycle event configuration
    kafka_incident_events_enabled: bool = False
    kafka_incident_events_topic: str = Field(
        default="incidenthub.incidents.v1",
        min_length=1,
    )
    kafka_incident_consumer_group_id: str = Field(
        default="incidenthub-incident-audit-v1",
        min_length=1,
    )

    # Redis command budgets and circuit breaker tuning.
    redis_connect_timeout_seconds: float = Field(default=0.5, gt=0, le=10, allow_inf_nan=False)
    redis_socket_timeout_seconds: float = Field(default=0.5, gt=0, le=10, allow_inf_nan=False)
    redis_max_connections: int = Field(default=20, ge=1, le=1000)
    redis_breaker_failure_threshold: int = Field(default=3, ge=1, le=100)
    redis_breaker_recovery_seconds: float = Field(default=10, gt=0, le=300, allow_inf_nan=False)

    rate_limit_enabled: bool = True
    # Opt in after starting Redis; preserve existing single-process mode.
    rate_limit_backend: Literal["memory", "redis"] = "memory"

    rate_limit_requests: int = Field(
        default=120,
        ge=1
    )

    rate_limit_window_seconds: int = Field(
        default=60,
        ge=1
    )

    auth_rate_limit_requests: int = Field(
        default=10,
        ge=1
    )

    rate_limit_user_requests: int = Field(default=60, ge=1)
    rate_limit_organization_requests: int = Field(default=600, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
