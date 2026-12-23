"""A* grid-based autonomous navigation planner."""

from __future__ import annotations

import heapq
import math

from resq.navigation.models import (
    GridPoint,
    NavigationPath,
    NavigationStatus,
)
from resq.simulation.environment.models import (
    DisasterEnvironment,
    TerrainType,
)


class AStarPlanner:
    """Find safe routes through a disaster environment using A*."""

    _ALLOWED_TERRAIN = frozenset(
        {
            TerrainType.LAND,
            TerrainType.ROAD,
        }
    )

    _MOVEMENTS = (
        (-1, -1, math.sqrt(2.0)),
        (0, -1, 1.0),
        (1, -1, math.sqrt(2.0)),
        (-1, 0, 1.0),
        (1, 0, 1.0),
        (-1, 1, math.sqrt(2.0)),
        (0, 1, 1.0),
        (1, 1, math.sqrt(2.0)),
    )

    def __init__(self, environment: DisasterEnvironment) -> None:
        self.environment = environment

    def find_path(
        self,
        start: GridPoint,
        goal: GridPoint,
    ) -> NavigationPath:
        """Calculate a safe route from start to goal."""

        if not self._in_bounds(start):
            return NavigationPath(
                status=NavigationStatus.INVALID_START,
                message="Start position is outside the environment.",
            )

        if not self._in_bounds(goal):
            return NavigationPath(
                status=NavigationStatus.INVALID_GOAL,
                message="Goal position is outside the environment.",
            )

        if not self.is_traversable(start):
            return NavigationPath(
                status=NavigationStatus.START_BLOCKED,
                message="Start position is not traversable.",
            )

        if not self.is_traversable(goal):
            return NavigationPath(
                status=NavigationStatus.GOAL_BLOCKED,
                message="Goal position is not traversable.",
            )

        start_key = (start.x, start.y)
        goal_key = (goal.x, goal.y)

        if start_key == goal_key:
            return NavigationPath(
                status=NavigationStatus.SUCCESS,
                points=(start,),
                total_cost=0.0,
                message="Start and goal are identical.",
            )

        open_heap: list[tuple[float, float, int, int]] = []
        heapq.heappush(
            open_heap,
            (self._heuristic(start_key, goal_key), 0.0, start.y, start.x),
        )

        came_from: dict[tuple[int, int], tuple[int, int]] = {}
        g_score = {start_key: 0.0}
        closed: set[tuple[int, int]] = set()

        while open_heap:
            _, current_cost, current_y, current_x = heapq.heappop(open_heap)
            current = (current_x, current_y)

            if current in closed:
                continue

            if current_cost > g_score.get(current, math.inf):
                continue

            if current == goal_key:
                return self._build_path(
                    came_from,
                    start_key,
                    goal_key,
                    current_cost,
                )

            closed.add(current)

            for dx, dy, movement_cost in self._MOVEMENTS:
                neighbor = (current_x + dx, current_y + dy)

                if neighbor in closed:
                    continue

                point = GridPoint(x=neighbor[0], y=neighbor[1])

                if not self.is_traversable(point):
                    continue

                if dx != 0 and dy != 0:
                    side_a = GridPoint(x=current_x + dx, y=current_y)
                    side_b = GridPoint(x=current_x, y=current_y + dy)

                    if not self.is_traversable(side_a):
                        continue

                    if not self.is_traversable(side_b):
                        continue

                tentative_cost = current_cost + movement_cost

                if tentative_cost >= g_score.get(neighbor, math.inf):
                    continue

                came_from[neighbor] = current
                g_score[neighbor] = tentative_cost

                priority = tentative_cost + self._heuristic(
                    neighbor,
                    goal_key,
                )

                heapq.heappush(
                    open_heap,
                    (
                        priority,
                        tentative_cost,
                        neighbor[1],
                        neighbor[0],
                    ),
                )

        return NavigationPath(
            status=NavigationStatus.NO_PATH,
            message="No traversable route exists between start and goal.",
        )

    def is_traversable(self, point: GridPoint) -> bool:
        """Check whether a grid position is safe for navigation."""

        if not self._in_bounds(point):
            return False

        cell = self.environment.get_cell(point.x, point.y)

        if cell is not None:
            if cell.terrain not in self._ALLOWED_TERRAIN:
                return False

            if cell.is_hazardous or cell.flood_depth_m > 0:
                return False

        return not self._intersects_obstacle(point)

    def _in_bounds(self, point: GridPoint) -> bool:
        return (
            0 <= point.x < self.environment.width
            and 0 <= point.y < self.environment.height
        )

    def _intersects_obstacle(self, point: GridPoint) -> bool:
        """Check whether a grid position intersects an obstacle."""

        for obstacle in self.environment.obstacles:
            distance = math.hypot(
                point.x - obstacle.x,
                point.y - obstacle.y,
            )

            if distance <= obstacle.radius_m:
                return True

        return False

    @staticmethod
    def _heuristic(
        current: tuple[int, int],
        goal: tuple[int, int],
    ) -> float:
        dx = abs(current[0] - goal[0])
        dy = abs(current[1] - goal[1])

        diagonal = min(dx, dy)
        straight = max(dx, dy) - diagonal

        return diagonal * math.sqrt(2.0) + straight

    @staticmethod
    def _build_path(
        came_from: dict[tuple[int, int], tuple[int, int]],
        start: tuple[int, int],
        goal: tuple[int, int],
        total_cost: float,
    ) -> NavigationPath:
        """Reconstruct the route from the predecessor map."""

        route = [goal]
        current = goal

        while current != start:
            current = came_from[current]
            route.append(current)

        route.reverse()

        return NavigationPath(
            status=NavigationStatus.SUCCESS,
            points=tuple(
                GridPoint(x=x, y=y)
                for x, y in route
            ),
            total_cost=total_cost,
            message="Safe route calculated successfully.",
        )
