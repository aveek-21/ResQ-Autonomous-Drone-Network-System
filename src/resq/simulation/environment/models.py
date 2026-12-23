"""Disaster environment models for ResQ simulation."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class TerrainType(StrEnum):
    """Types of terrain represented in the simulation."""

    LAND = "land"
    WATER = "water"
    FLOODED_LAND = "flooded_land"
    ROAD = "road"
    BUILDING = "building"
    UNKNOWN = "unknown"


class WeatherCondition(StrEnum):
    """Weather conditions affecting simulated operations."""

    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    HEAVY_RAIN = "heavy_rain"
    FOG = "fog"
    STORM = "storm"


class ObstacleType(StrEnum):
    """Physical obstacles in the simulated environment."""

    BUILDING = "building"
    TREE = "tree"
    POWER_LINE = "power_line"
    BRIDGE = "bridge"
    DEBRIS = "debris"
    UNKNOWN = "unknown"


class EnvironmentCell(BaseModel):
    """A single grid cell in the disaster environment."""

    model_config = ConfigDict(validate_assignment=True)

    x: int
    y: int
    terrain: TerrainType = TerrainType.LAND
    flood_depth_m: float = Field(default=0.0, ge=0.0)
    is_hazardous: bool = False

    def mark_flooded(self, depth_m: float) -> None:
        """Update a cell with a flood depth."""
        if depth_m < 0:
            raise ValueError("Flood depth cannot be negative.")

        self.flood_depth_m = depth_m
        self.terrain = (
            TerrainType.FLOODED_LAND if depth_m > 0 else TerrainType.LAND
        )
        self.is_hazardous = depth_m > 0


class Obstacle(BaseModel):
    """An obstacle occupying a position in the environment."""

    obstacle_id: str = Field(min_length=1)
    obstacle_type: ObstacleType
    x: float
    y: float
    height_m: float = Field(default=1.0, ge=0.0)
    radius_m: float = Field(default=1.0, gt=0.0)


class WeatherState(BaseModel):
    """Current simulated weather conditions."""

    model_config = ConfigDict(validate_assignment=True)

    condition: WeatherCondition = WeatherCondition.CLEAR
    wind_speed_mps: float = Field(default=0.0, ge=0.0)
    wind_direction_deg: float = Field(default=0.0, ge=0.0, lt=360.0)
    visibility_m: float = Field(default=10000.0, gt=0.0)
    rainfall_mm_per_hour: float = Field(default=0.0, ge=0.0)


class DisasterEnvironment(BaseModel):
    """Complete environment state for a simulation scenario."""

    model_config = ConfigDict(validate_assignment=True)

    width: int = Field(gt=0)
    height: int = Field(gt=0)

    cells: list[EnvironmentCell] = Field(default_factory=list)
    obstacles: list[Obstacle] = Field(default_factory=list)
    weather: WeatherState = Field(default_factory=WeatherState)

    def add_obstacle(self, obstacle: Obstacle) -> None:
        """Add an obstacle with a unique identifier."""
        if any(
            existing.obstacle_id == obstacle.obstacle_id
            for existing in self.obstacles
        ):
            raise ValueError(
                f"Obstacle already exists: {obstacle.obstacle_id}"
            )

        self.obstacles.append(obstacle)

    def get_cell(self, x: int, y: int) -> EnvironmentCell | None:
        """Find an environment cell by grid coordinates."""
        return next(
            (
                cell
                for cell in self.cells
                if cell.x == x and cell.y == y
            ),
            None,
        )
