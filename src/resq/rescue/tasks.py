"""Lifecycle management for rescue tasks."""

from __future__ import annotations

from typing import ClassVar
from uuid import uuid4

from resq.rescue.enums import IncidentPriority, TaskStatus
from resq.rescue.exceptions import InvalidTaskTransitionError, TaskNotFoundError
from resq.rescue.models import RescueTask


class RescueTaskManager:
    _TRANSITIONS: ClassVar[dict[TaskStatus, frozenset[TaskStatus]]] = {
        TaskStatus.CREATED: frozenset(
            {TaskStatus.VALIDATED, TaskStatus.REJECTED, TaskStatus.CANCELLED}
        ),
        TaskStatus.VALIDATED: frozenset(
            {TaskStatus.PRIORITIZED, TaskStatus.REJECTED, TaskStatus.CANCELLED}
        ),
        TaskStatus.PRIORITIZED: frozenset(
            {TaskStatus.READY, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
        ),
        TaskStatus.READY: frozenset(
            {TaskStatus.ASSIGNED, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
        ),
        TaskStatus.ASSIGNED: frozenset(
            {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
        ),
        TaskStatus.IN_PROGRESS: frozenset(
            {
                TaskStatus.BLOCKED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
            }
        ),
        TaskStatus.BLOCKED: frozenset(
            {
                TaskStatus.READY,
                TaskStatus.ASSIGNED,
                TaskStatus.CANCELLED,
                TaskStatus.FAILED,
            }
        ),
        TaskStatus.COMPLETED: frozenset(),
        TaskStatus.FAILED: frozenset({TaskStatus.READY, TaskStatus.CANCELLED}),
        TaskStatus.CANCELLED: frozenset(),
        TaskStatus.REJECTED: frozenset(),
    }

    def __init__(self) -> None:
        self._tasks: dict[str, RescueTask] = {}

    def create_task(
        self,
        incident_id: str,
        objective: str,
        *,
        task_id: str | None = None,
        priority: IncidentPriority = IncidentPriority.NORMAL,
        mission_id: str | None = None,
        assigned_drone_id: str | None = None,
        assigned_resource_ids: tuple[str, ...] = (),
        creation_simulation_time: float = 0.0,
    ) -> RescueTask:
        for task in self._tasks.values():
            if (
                task.incident_id == incident_id
                and task.objective == objective
                and task.status
                not in {
                    TaskStatus.COMPLETED,
                    TaskStatus.FAILED,
                    TaskStatus.CANCELLED,
                    TaskStatus.REJECTED,
                }
            ):
                raise ValueError("A duplicate active task already exists.")
        task_id = task_id or f"RT-{uuid4().hex}"
        if task_id in self._tasks:
            raise ValueError(f"Task already exists: {task_id}")
        task = RescueTask(
            task_id=task_id,
            incident_id=incident_id,
            objective=objective,
            priority=priority,
            mission_id=mission_id,
            assigned_drone_id=assigned_drone_id,
            assigned_resource_ids=assigned_resource_ids,
            creation_simulation_time=creation_simulation_time,
        )
        self._tasks[task_id] = task
        return task

    create = create_task
    create_rescue_task = create_task

    def get_task(self, task_id: str) -> RescueTask:
        if task_id not in self._tasks:
            raise TaskNotFoundError(f"Task not found: {task_id}")
        return self._tasks[task_id]

    get = get_task

    def get_all_tasks(self) -> dict[str, RescueTask]:
        return self._tasks.copy()

    def list_by_status(self, status: TaskStatus) -> tuple[RescueTask, ...]:
        return tuple(task for task in self._tasks.values() if task.status == status)

    def transition(
        self,
        task_id: str,
        status: TaskStatus,
        *,
        completion_details: str | None = None,
        assigned_drone_id: str | None = None,
        assigned_resource_ids: tuple[str, ...] | None = None,
    ) -> RescueTask:
        task = self.get_task(task_id)
        if status not in self._TRANSITIONS[task.status]:
            raise InvalidTaskTransitionError(
                f"Cannot transition task {task_id} "
                f"from {task.status.value} to {status.value}."
            )
        updates: dict = {"status": status}
        if completion_details is not None:
            updates["completion_details"] = completion_details
        if assigned_drone_id is not None:
            updates["assigned_drone_id"] = assigned_drone_id
        if assigned_resource_ids is not None:
            updates["assigned_resource_ids"] = assigned_resource_ids
        updated = task.model_copy(update=updates)
        self._tasks[task_id] = updated
        return updated

    def validate_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.VALIDATED)

    def prioritize_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.PRIORITIZED)

    def ready_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.READY)

    def assign_task(
        self,
        task_id: str,
        drone_id: str | None = None,
        resource_ids: tuple[str, ...] | None = None,
    ) -> RescueTask:
        return self.transition(
            task_id,
            TaskStatus.ASSIGNED,
            assigned_drone_id=drone_id,
            assigned_resource_ids=resource_ids,
        )

    def start_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.IN_PROGRESS)

    def block_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.BLOCKED)

    pause_task = block_task

    def complete_task(
        self,
        task_id: str,
        details: str | None = None,
    ) -> RescueTask:
        return self.transition(
            task_id,
            TaskStatus.COMPLETED,
            completion_details=details,
        )

    def fail_task(
        self,
        task_id: str,
        details: str | None = None,
    ) -> RescueTask:
        return self.transition(
            task_id,
            TaskStatus.FAILED,
            completion_details=details,
        )

    def cancel_task(
        self,
        task_id: str,
        details: str | None = None,
    ) -> RescueTask:
        return self.transition(
            task_id,
            TaskStatus.CANCELLED,
            completion_details=details,
        )

    def reject_task(self, task_id: str) -> RescueTask:
        return self.transition(task_id, TaskStatus.REJECTED)

    def resume_task(self, task_id: str) -> RescueTask:
        task = self.get_task(task_id)
        if task.status != TaskStatus.BLOCKED:
            raise InvalidTaskTransitionError("Only blocked tasks can be resumed.")
        return self.transition(task_id, TaskStatus.READY)
