"""Vehicle command lifecycle and safe setpoint validation."""

from __future__ import annotations

from uuid import uuid4

from resq.integration.coordinate import validate_setpoint
from resq.integration.models import CommandLifecycle, CommandResult


class CommandManager:
    def __init__(self) -> None:
        self._commands: dict[str, CommandResult] = {}

    def create(self, vehicle_id: str, action: str) -> CommandResult:
        command = CommandResult(
            command_id=uuid4().hex,
            vehicle_id=vehicle_id,
            lifecycle=CommandLifecycle.CREATED,
            action=action,
        )
        self._commands[command.command_id] = command
        return command

    def transition(
        self,
        command_id: str,
        lifecycle: CommandLifecycle,
        *,
        accepted: bool | None = None,
        completed: bool = False,
        message: str = "",
    ) -> CommandResult:
        if command_id not in self._commands:
            raise KeyError(f"Command not found: {command_id}")
        current = self._commands[command_id]
        if accepted is None:
            accepted = current.accepted
        updated = current.model_copy(
            update={
                "lifecycle": lifecycle,
                "accepted": accepted,
                "completed": completed,
                "message": message,
            }
        )
        self._commands[command_id] = updated
        return updated

    def get(self, command_id: str) -> CommandResult:
        if command_id not in self._commands:
            raise KeyError(f"Command not found: {command_id}")
        return self._commands[command_id]

    def get_all(self) -> dict[str, CommandResult]:
        return self._commands.copy()

    @staticmethod
    def validate_position(
        position_m: tuple[float, float, float],
    ) -> tuple[float, float, float]:
        return validate_setpoint(position_m)
