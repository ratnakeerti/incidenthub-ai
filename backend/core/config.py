
from functools import lru_cache

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)
from sqlalchemy.engine import URL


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


@lru_cache
def get_settings() -> Settings:
    return Settings()
