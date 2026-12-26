import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


class RedisSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(default=6379, ge=1, le=65535)
    username: str | None = None
    password: str | None = None


class GrpcMaxSettings(BaseModel):
    workers: int = Field(default=10, ge=1)


class GrpcShutdownGraceSettings(BaseModel):
    seconds: float = Field(default=5.0, ge=0)


class GrpcShutdownSettings(BaseModel):
    grace: GrpcShutdownGraceSettings = Field(default_factory=GrpcShutdownGraceSettings)


class GrpcSettings(BaseModel):
    host: str = "[::]"
    port: int = Field(default=50051, ge=1, le=65535)
    max: GrpcMaxSettings = Field(default_factory=GrpcMaxSettings)
    shutdown: GrpcShutdownSettings = Field(default_factory=GrpcShutdownSettings)


class LogSettings(BaseModel):
    level: str = Field(pattern=r"^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    format: str
    date_format: str


class Settings(BaseSettings):
    redis: RedisSettings = Field(default_factory=RedisSettings)
    grpc: GrpcSettings = Field(default_factory=GrpcSettings)
    log: LogSettings = Field(default_factory=LogSettings)
    model_config = SettingsConfigDict(
        env_nested_delimiter="__",
        nested_model_default_partial_update=True,
        extra="ignore",
    )


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Configuratiebestand ontbreekt: {path}")

    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()

    for key, value in override.items():
        if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
        ):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value

    return result


@lru_cache
def get_settings() -> Settings:
    environment = os.getenv("APP_ENV", "dev").lower()

    if environment not in {"dev", "tst", "acc", "prd"}:
        raise ValueError(f"Onbekende omgeving: {environment}")

    base = load_yaml(CONFIG_DIR / "application.yml")
    specific = load_yaml(
        CONFIG_DIR / f"application-{environment}.yml"
    )

    config = deep_merge(base, specific)

    return Settings(**config)