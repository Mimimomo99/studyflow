from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STUDYFLOW_", env_file=ROOT / ".env", extra="ignore"
    )
    database_url: str = f"sqlite:///{(ROOT / 'data' / 'studyflow.db').as_posix()}"
    timezone: str = "Asia/Shanghai"
    frontend_dist: Path = ROOT / "frontend" / "dist"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @field_validator("database_url")
    @classmethod
    def local_sqlite(cls, value: str) -> str:
        if not value.startswith("sqlite:///"):
            raise ValueError("Phase 2 supports file-based SQLite only")
        parsed = make_url(value)
        database = Path(parsed.database)
        if not database.is_absolute():
            database = ROOT / database
        return parsed.set(database=str(database.resolve())).render_as_string(hide_password=False)


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LLM_", env_file=ROOT / ".env", extra="ignore")
    api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    base_url: str = "https://api.openai.com/v1"
    model: str = Field(default="gpt-6-luna", min_length=1, max_length=200)
    response_format: Literal["json_schema", "json_object"] = "json_schema"
    reasoning_effort: Literal["none", "low", "medium", "high"] | None = "none"
    token_limit_field: Literal["max_completion_tokens", "max_tokens"] = "max_completion_tokens"
    max_output_tokens: int = Field(default=2400, ge=256, le=8192)
    request_timeout_seconds: float = Field(default=20, ge=1, le=60)
    total_timeout_seconds: float = Field(default=50, ge=1, le=120)
    max_retries: int = Field(default=1, ge=0, le=2)

    @field_validator("reasoning_effort", mode="before")
    @classmethod
    def optional_reasoning(cls, value):
        return None if value == "" else value

    @field_validator("base_url")
    @classmethod
    def valid_base_url(cls, value):
        parsed = urlsplit(value)
        _ = parsed.port  # Validate numeric port and range before constructing an SDK client.
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
                )
            )
        ):
            raise ValueError(
                "模型地址需要 HTTPS；本机服务可使用 HTTP；地址中不能包含凭据或查询参数。"
            )
        return value.rstrip("/")

    @property
    def configured(self):
        return bool(self.api_key.get_secret_value().strip())
