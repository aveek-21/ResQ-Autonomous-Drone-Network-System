"""Tests for the ResQ disaster environment models."""

import pytest
from pydantic import ValidationError

from resq.simulation.environment.models import (
    DisasterEnvironment,
    EnvironmentCell,
    Obstacle,
    ObstacleType,
    TerrainType,
    WeatherCondition,
    WeatherState,
)


def test_environment_creation() -> None:
    environment = DisasterEnvironment(width=100, height=100)

    assert environment.width == 100
    assert environment.height == 100
    assert environment.cells == []
    assert environment.obstacles == []
    assert environment.weather.condition == WeatherCondition.CLEAR


def test_invalid_environment_dimensions() -> None:
    with pytest.raises(ValidationError):
        DisasterEnvironment(width=0, height=100)


def test_environment_cell_creation() -> None:
    cell = EnvironmentCell(x=5, y=10)

    assert cell.x == 5
    assert cell.y == 10
    assert cell.terrain == TerrainType.LAND
    assert cell.flood_depth_m == 0.0
    assert cell.is_hazardous is False


def test_mark_cell_flooded() -> None:
    cell = EnvironmentCell(x=5, y=10)

    cell.mark_flooded(2.5)

    assert cell.flood_depth_m == 2.5
    assert cell.terrain == TerrainType.FLOODED_LAND
    assert cell.is_hazardous is True


def test_clear_flooded_cell() -> None:
    cell = EnvironmentCell(
        x=5,
        y=10,
        terrain=TerrainType.FLOODED_LAND,
        flood_depth_m=2.0,
        is_hazardous=True,
    )

    cell.mark_flooded(0.0)

    assert cell.terrain == TerrainType.LAND
    assert cell.is_hazardous is False


def test_negative_flood_depth_rejected() -> None:
    cell = EnvironmentCell(x=0, y=0)

    with pytest.raises(ValueError):
        cell.mark_flooded(-1.0)


def test_obstacle_creation() -> None:
    obstacle = Obstacle(
        obstacle_id="OBS-001",
        obstacle_type=ObstacleType.BUILDING,
        x=20.0,
        y=30.0,
        height_m=15.0,
        radius_m=5.0,
    )

    assert obstacle.obstacle_id == "OBS-001"
    assert obstacle.obstacle_type == ObstacleType.BUILDING
    assert obstacle.height_m == 15.0


def test_invalid_obstacle_radius() -> None:
    with pytest.raises(ValidationError):
        Obstacle(
            obstacle_id="OBS-002",
            obstacle_type=ObstacleType.TREE,
            x=10.0,
            y=10.0,
            radius_m=0.0,
        )


def test_add_obstacle() -> None:
    environment = DisasterEnvironment(width=100, height=100)

    obstacle = Obstacle(
        obstacle_id="OBS-003",
        obstacle_type=ObstacleType.TREE,
        x=10.0,
        y=20.0,
    )

    environment.add_obstacle(obstacle)

    assert len(environment.obstacles) == 1
    assert environment.obstacles[0].obstacle_id == "OBS-003"


def test_duplicate_obstacle_rejected() -> None:
    environment = DisasterEnvironment(width=100, height=100)

    obstacle = Obstacle(
        obstacle_id="OBS-004",
        obstacle_type=ObstacleType.BRIDGE,
        x=10.0,
        y=20.0,
    )

    environment.add_obstacle(obstacle)

    with pytest.raises(ValueError):
        environment.add_obstacle(obstacle)


def test_get_existing_cell() -> None:
    cell = EnvironmentCell(x=5, y=10)
    environment = DisasterEnvironment(
        width=100,
        height=100,
        cells=[cell],
    )

    assert environment.get_cell(5, 10) == cell


def test_get_missing_cell() -> None:
    environment = DisasterEnvironment(width=100, height=100)

    assert environment.get_cell(5, 10) is None


def test_weather_state() -> None:
    weather = WeatherState(
        condition=WeatherCondition.HEAVY_RAIN,
        wind_speed_mps=12.0,
        wind_direction_deg=180.0,
        visibility_m=500.0,
        rainfall_mm_per_hour=25.0,
    )

    assert weather.condition == WeatherCondition.HEAVY_RAIN
    assert weather.wind_speed_mps == 12.0
    assert weather.visibility_m == 500.0
    assert weather.rainfall_mm_per_hour == 25.0


def test_invalid_weather_values() -> None:
    with pytest.raises(ValidationError):
        WeatherState(wind_speed_mps=-5.0)

    with pytest.raises(ValidationError):
        WeatherState(wind_direction_deg=360.0)

    with pytest.raises(ValidationError):
        WeatherState(visibility_m=0.0)
