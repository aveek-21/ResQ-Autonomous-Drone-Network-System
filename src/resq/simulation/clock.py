"""Deterministic fixed-timestep simulation clock."""

from __future__ import annotations


class SimulationClock:
    """Manage deterministic simulation time using fixed-size ticks."""

    def __init__(self, tick_rate_hz: int = 10) -> None:
        if isinstance(tick_rate_hz, bool) or not isinstance(tick_rate_hz, int):
            raise TypeError("tick_rate_hz must be an integer.")

        if tick_rate_hz <= 0:
            raise ValueError("tick_rate_hz must be greater than zero.")

        self._tick_rate_hz = tick_rate_hz
        self._tick_count = 0
        self._paused = False

    @property
    def tick_rate_hz(self) -> int:
        """Return the number of simulation ticks per second."""
        return self._tick_rate_hz

    @property
    def delta_time(self) -> float:
        """Return the duration of one simulation tick in seconds."""
        return 1.0 / self._tick_rate_hz

    @property
    def tick_count(self) -> int:
        """Return the number of completed simulation ticks."""
        return self._tick_count

    @property
    def simulation_time(self) -> float:
        """Return elapsed simulation time in seconds."""
        return self._tick_count / self._tick_rate_hz

    @property
    def is_paused(self) -> bool:
        """Return whether the simulation clock is paused."""
        return self._paused

    def advance(self, steps: int = 1) -> int:
        """Advance the clock by a specified number of ticks."""
        if isinstance(steps, bool) or not isinstance(steps, int):
            raise TypeError("steps must be an integer.")

        if steps <= 0:
            raise ValueError("steps must be greater than zero.")

        if not self._paused:
            self._tick_count += steps

        return self._tick_count

    def pause(self) -> None:
        """Pause simulation time."""
        self._paused = True

    def resume(self) -> None:
        """Resume simulation time."""
        self._paused = False

    def reset(self) -> None:
        """Reset simulation time and resume the clock."""
        self._tick_count = 0
        self._paused = False
