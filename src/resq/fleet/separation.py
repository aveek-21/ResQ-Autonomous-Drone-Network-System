"""Low-level separation calculations."""

from __future__ import annotations

import math

from resq.simulation.drones.state import Vector3D


class SeparationCalculator:
    @staticmethod
    def horizontal_distance(first: Vector3D, second: Vector3D) -> float:
        return math.hypot(first.x - second.x, first.y - second.y)

    @staticmethod
    def vertical_distance(first: Vector3D, second: Vector3D) -> float:
        return abs(first.z - second.z)

    @staticmethod
    def distance(first: Vector3D, second: Vector3D) -> float:
        return math.sqrt(
            (first.x - second.x) ** 2
            + (first.y - second.y) ** 2
            + (first.z - second.z) ** 2
        )

    @staticmethod
    def predicted_position(
        position: Vector3D,
        velocity: Vector3D,
        seconds: float,
    ) -> Vector3D:
        return Vector3D(
            x=position.x + velocity.x * seconds,
            y=position.y + velocity.y * seconds,
            z=position.z + velocity.z * seconds,
        )
