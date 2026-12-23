from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração lida do ambiente ou do arquivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    zapi_instance_id: str = Field(min_length=1)
    zapi_instance_token: SecretStr = Field(min_length=1)
    zapi_client_token: SecretStr = Field(min_length=1)
    zapi_url: str = "https://api.z-api.io"

    public_url: str
    webhook_secret: SecretStr

    agent_url: str = "http://localhost:8080"
    agent_id: str = Field(min_length=1)
    agent_auth_secret: SecretStr = SecretStr("")
    agent_timeout: float = 120

    stripe_api_key: SecretStr = SecretStr("")
    payment_poll_seconds: float = 30

    start_keyword: str = ""
    welcome_message: str = "Olá! Como posso ajudar?"

    @field_validator("public_url")
    @classmethod
    def require_https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("a Z-API só aceita endereço HTTPS")
        return value.rstrip("/")

    @field_validator("webhook_secret")
    @classmethod
    def require_strong_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32 or not (secret.isascii() and secret.isalnum()):
            raise ValueError("use pelo menos 32 letras e números (openssl rand -hex 32)")
        return value

    @property
    def webhook_path(self) -> str:
        return f"/webhooks/zapi/{self.webhook_secret.get_secret_value()}"
