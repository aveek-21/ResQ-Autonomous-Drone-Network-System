"""Tests for the deterministic simulation clock."""

import pytest

from resq.simulation.clock import SimulationClock


def test_clock_initial_state() -> None:
    clock = SimulationClock()

    assert clock.tick_rate_hz == 10
    assert clock.tick_count == 0
    assert clock.simulation_time == 0.0
    assert clock.delta_time == 0.1
    assert clock.is_paused is False


def test_clock_advances_one_tick() -> None:
    clock = SimulationClock(tick_rate_hz=10)

    assert clock.advance() == 1
    assert clock.simulation_time == 0.1


def test_clock_advances_multiple_ticks() -> None:
    clock = SimulationClock(tick_rate_hz=20)

    assert clock.advance(5) == 5
    assert clock.simulation_time == 0.25


def test_paused_clock_does_not_advance() -> None:
    clock = SimulationClock()
    clock.pause()

    assert clock.advance() == 0
    assert clock.simulation_time == 0.0


def test_clock_resumes_after_pause() -> None:
    clock = SimulationClock()
    clock.pause()
    clock.resume()

    assert clock.advance() == 1


def test_clock_reset() -> None:
    clock = SimulationClock()
    clock.advance(10)
    clock.pause()
    clock.reset()

    assert clock.tick_count == 0
    assert clock.simulation_time == 0.0
    assert clock.is_paused is False


@pytest.mark.parametrize("rate", [0, -1])
def test_clock_rejects_invalid_tick_rate(rate: int) -> None:
    with pytest.raises(ValueError):
        SimulationClock(tick_rate_hz=rate)


@pytest.mark.parametrize("rate", [True, 10.5, "10"])
def test_clock_rejects_non_integer_tick_rate(rate: object) -> None:
    with pytest.raises(TypeError):
        SimulationClock(tick_rate_hz=rate)  # type: ignore[arg-type]


@pytest.mark.parametrize("steps", [0, -1])
def test_clock_rejects_invalid_steps(steps: int) -> None:
    clock = SimulationClock()

    with pytest.raises(ValueError):
        clock.advance(steps)


@pytest.mark.parametrize("steps", [True, 1.5, "2"])
def test_clock_rejects_non_integer_steps(steps: object) -> None:
    clock = SimulationClock()

    with pytest.raises(TypeError):
        clock.advance(steps)  # type: ignore[arg-type]
