from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config" / "settings.yaml"


class APIConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"


class PathsConfig(BaseModel):
    data_dir: str = "datasets"
    models_dir: str = "models"
    logs_dir: str = "logs"


class SimulationConfig(BaseModel):
    enabled: bool = True
    update_rate_hz: int = Field(default=10, ge=1, le=1000)
    max_drones: int = Field(default=5, ge=1, le=100)


class SafetyConfig(BaseModel):
    require_operator_authorization: bool = True
    enable_emergency_stop: bool = True
    enforce_geofence: bool = True


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RESQ_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    project_name: str = "ResQ Autonomous Drone Network"
    version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True

    api: APIConfig = Field(default_factory=APIConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (
            env_settings,
            dotenv_settings,
            init_settings,
            file_secret_settings,
        )


def load_settings(config_file: Path | str | None = None) -> AppSettings:
    """Load YAML configuration and validate it using Pydantic."""
    file_path = Path(config_file) if config_file else DEFAULT_CONFIG_FILE

    if not file_path.is_absolute():
        file_path = PROJECT_ROOT / file_path

    if not file_path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")

    with file_path.open("r", encoding="utf-8-sig") as file:
        config_data = yaml.safe_load(file) or {}

    if not isinstance(config_data, dict):
        raise TypeError("Configuration YAML must contain a mapping at its root.")

    return AppSettings(**config_data)


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached application settings."""
    return load_settings()
