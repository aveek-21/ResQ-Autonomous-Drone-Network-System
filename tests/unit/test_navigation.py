"""Tests for ResQ autonomous navigation."""

import math

from resq.navigation import (
    AStarPlanner,
    GridPoint,
    NavigationStatus,
)
from resq.simulation.environment.models import (
    DisasterEnvironment,
    EnvironmentCell,
    Obstacle,
    ObstacleType,
    TerrainType,
)


def make_environment(
    width: int = 10,
    height: int = 10,
) -> DisasterEnvironment:
    return DisasterEnvironment(width=width, height=height)


def test_find_straight_path() -> None:
    planner = AStarPlanner(make_environment())

    result = planner.find_path(
        GridPoint(x=1, y=1),
        GridPoint(x=5, y=1),
    )

    assert result.status == NavigationStatus.SUCCESS
    assert result.is_success
    assert result.points[0] == GridPoint(x=1, y=1)
    assert result.points[-1] == GridPoint(x=5, y=1)
    assert result.total_cost == 4.0


def test_find_diagonal_path() -> None:
    planner = AStarPlanner(make_environment())

    result = planner.find_path(
        GridPoint(x=1, y=1),
        GridPoint(x=4, y=4),
    )

    assert result.is_success
    assert result.total_cost == 3 * math.sqrt(2.0)


def test_missing_cells_are_treated_as_land() -> None:
    planner = AStarPlanner(make_environment())

    result = planner.find_path(
        GridPoint(x=0, y=0),
        GridPoint(x=5, y=5),
    )

    assert result.is_success


def test_water_cell_is_blocked() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(x=2, y=2, terrain=TerrainType.WATER)
    )

    planner = AStarPlanner(environment)

    assert not planner.is_traversable(GridPoint(x=2, y=2))


def test_flooded_cell_is_blocked() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(
            x=2,
            y=2,
            terrain=TerrainType.FLOODED_LAND,
            flood_depth_m=1.5,
            is_hazardous=True,
        )
    )

    planner = AStarPlanner(environment)

    assert not planner.is_traversable(GridPoint(x=2, y=2))


def test_hazardous_land_cell_is_blocked() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(
            x=2,
            y=2,
            is_hazardous=True,
        )
    )

    planner = AStarPlanner(environment)

    assert not planner.is_traversable(GridPoint(x=2, y=2))


def test_unknown_terrain_is_blocked() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(x=2, y=2, terrain=TerrainType.UNKNOWN)
    )

    planner = AStarPlanner(environment)

    assert not planner.is_traversable(GridPoint(x=2, y=2))


def test_obstacle_blocks_navigation() -> None:
    environment = make_environment()
    environment.add_obstacle(
        Obstacle(
            obstacle_id="OBS-001",
            obstacle_type=ObstacleType.BUILDING,
            x=3.0,
            y=3.0,
            radius_m=1.0,
        )
    )

    planner = AStarPlanner(environment)

    assert not planner.is_traversable(GridPoint(x=3, y=3))
    assert not planner.is_traversable(GridPoint(x=3, y=4))


def test_planner_routes_around_obstacle() -> None:
    environment = make_environment(8, 8)
    environment.add_obstacle(
        Obstacle(
            obstacle_id="OBS-002",
            obstacle_type=ObstacleType.TREE,
            x=3.0,
            y=3.0,
            radius_m=0.8,
        )
    )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=1, y=3),
        GridPoint(x=5, y=3),
    )

    assert result.is_success
    assert GridPoint(x=3, y=3) not in result.points


def test_no_path_when_barrier_blocks_grid() -> None:
    environment = make_environment(5, 5)

    for y in range(5):
        environment.cells.append(
            EnvironmentCell(
                x=2,
                y=y,
                terrain=TerrainType.WATER,
            )
        )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=0, y=2),
        GridPoint(x=4, y=2),
    )

    assert result.status == NavigationStatus.NO_PATH
    assert result.points == ()


def test_diagonal_corner_cutting_is_prevented() -> None:
    environment = make_environment(3, 3)
    environment.cells.extend(
        [
            EnvironmentCell(x=1, y=0, terrain=TerrainType.WATER),
            EnvironmentCell(x=0, y=1, terrain=TerrainType.WATER),
        ]
    )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=0, y=0),
        GridPoint(x=1, y=1),
    )

    assert result.status == NavigationStatus.NO_PATH


def test_invalid_start_outside_environment() -> None:
    planner = AStarPlanner(make_environment())

    result = planner.find_path(
        GridPoint(x=-1, y=0),
        GridPoint(x=5, y=5),
    )

    assert result.status == NavigationStatus.INVALID_START


def test_invalid_goal_outside_environment() -> None:
    planner = AStarPlanner(make_environment())

    result = planner.find_path(
        GridPoint(x=0, y=0),
        GridPoint(x=10, y=5),
    )

    assert result.status == NavigationStatus.INVALID_GOAL


def test_blocked_start_is_rejected() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(x=0, y=0, terrain=TerrainType.WATER)
    )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=0, y=0),
        GridPoint(x=5, y=5),
    )

    assert result.status == NavigationStatus.START_BLOCKED


def test_blocked_goal_is_rejected() -> None:
    environment = make_environment()
    environment.cells.append(
        EnvironmentCell(x=5, y=5, terrain=TerrainType.BUILDING)
    )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=0, y=0),
        GridPoint(x=5, y=5),
    )

    assert result.status == NavigationStatus.GOAL_BLOCKED


def test_start_equals_goal() -> None:
    planner = AStarPlanner(make_environment())

    point = GridPoint(x=3, y=3)
    result = planner.find_path(point, point)

    assert result.is_success
    assert result.points == (point,)
    assert result.total_cost == 0.0


def test_route_avoids_flooded_cells() -> None:
    environment = make_environment(7, 7)
    environment.cells.append(
        EnvironmentCell(
            x=3,
            y=3,
            terrain=TerrainType.FLOODED_LAND,
            flood_depth_m=2.0,
            is_hazardous=True,
        )
    )

    planner = AStarPlanner(environment)

    result = planner.find_path(
        GridPoint(x=1, y=3),
        GridPoint(x=5, y=3),
    )

    assert result.is_success
    assert GridPoint(x=3, y=3) not in result.points
