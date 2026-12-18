import pytest
from pydantic import ValidationError

from resq.config.settings import load_settings


def test_load_default_configuration():
    settings = load_settings()
    assert settings.project_name == "ResQ Autonomous Drone Network"
    assert settings.environment == "development"
    assert settings.api.port == 8000
    assert settings.simulation.max_drones == 5


def test_environment_variable_override(monkeypatch):
    monkeypatch.setenv("RESQ_API__PORT", "9000")
    monkeypatch.setenv("RESQ_SIMULATION__MAX_DRONES", "3")

    settings = load_settings()

    assert settings.api.port == 9000
    assert settings.simulation.max_drones == 3


def test_invalid_api_port(monkeypatch):
    monkeypatch.setenv("RESQ_API__PORT", "70000")

    with pytest.raises(ValidationError):
        load_settings()


def test_missing_configuration_file(tmp_path):
    missing_file = tmp_path / "missing.yaml"

    with pytest.raises(FileNotFoundError):
        load_settings(missing_file)


def test_invalid_yaml_root(tmp_path):
    invalid_file = tmp_path / "invalid.yaml"
    invalid_file.write_text("- item1\n- item2", encoding="utf-8")

    with pytest.raises(TypeError):
        load_settings(invalid_file)

