import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    ENV: str = "production"
    DEBUG: bool = False
    VAULT_HOST: str = "0.0.0.0"
    VAULT_PORT: int = 8000

    # Master encryption key (Base64 or Hex encoded 32 bytes)
    VAULT_MASTER_KEY: str = Field(
        ...,
        description="32-byte AES-256 master key encoded in base64 or hex"
    )

    # JWT Authentication
    JWT_SECRET_KEY: str = Field(
        ...,
        description="Secret key for signing JWT tokens"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60

    # Initial Admin Seed
    INITIAL_ADMIN_USER: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = "AdminSecureVaultPassword2026!"

    # Vault Database (MySQL)
    VAULT_DB_HOST: str = "localhost"
    VAULT_DB_PORT: int = 3306
    VAULT_DB_USER: str = "vault_user"
    VAULT_DB_PASSWORD: str = "vault_password"
    VAULT_DB_NAME: str = "vault_db"
    DATABASE_URL: str | None = None

    # Target Database (Simulated App DB for rotation)
    TARGET_DB_HOST: str = "localhost"
    TARGET_DB_PORT: int = 3306
    TARGET_DB_ADMIN_USER: str = "root"
    TARGET_DB_ADMIN_PASSWORD: str = "target_root_password"
    TARGET_DB_APP_USER: str = "app_user"
    TARGET_DB_NAME: str = "application_db"

    # Rotation interval
    ROTATION_CHECK_INTERVAL_SECONDS: int = 60

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"mysql+pymysql://{self.VAULT_DB_USER}:{self.VAULT_DB_PASSWORD}@"
            f"{self.VAULT_DB_HOST}:{self.VAULT_DB_PORT}/{self.VAULT_DB_NAME}"
        )


settings = Settings(
    _env_file=".env" if os.path.exists(".env") else None
)
