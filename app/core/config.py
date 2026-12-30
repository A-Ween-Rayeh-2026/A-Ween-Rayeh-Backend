from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Application settings, read from environment variables or `.env`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    # Addresses whose pages may call the API from a browser.
    cors_origins: list[str] = ["http://localhost:3000"]
    # True in production, which runs over HTTPS. Browsers then send the cookie only over HTTPS.
    session_cookie_secure: bool = False
    # Signs the sign-in tokens. Changing it signs every user out. HS256 needs at least 32 bytes.
    jwt_secret: str = Field(min_length=32)

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


settings = Settings()
