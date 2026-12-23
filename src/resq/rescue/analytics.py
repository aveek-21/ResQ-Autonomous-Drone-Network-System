"""Immutable rescue operational analytics."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from resq.rescue.enums import IncidentPriority, IncidentStatus, TaskStatus
from resq.rescue.registry import IncidentRegistry
from resq.rescue.resources import RescueResourceRegistry
from resq.rescue.tasks import RescueTaskManager


class RescueAnalytics(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_incidents: int = Field(ge=0)
    unverified_incidents: int = Field(ge=0)
    confirmed_incidents: int = Field(ge=0)
    resolved_incidents: int = Field(ge=0)
    rejected_detections: int = Field(ge=0)
    open_tasks: int = Field(ge=0)
    completed_tasks: int = Field(ge=0)
    failed_tasks: int = Field(ge=0)
    priority_distribution: dict[str, int]
    resource_utilization: float = Field(ge=0.0, le=1.0)


class RescueAnalyticsService:
    def __init__(
        self,
        registry: IncidentRegistry,
        task_manager: RescueTaskManager,
        resource_registry: RescueResourceRegistry | None = None,
    ) -> None:
        self.registry = registry
        self.task_manager = task_manager
        self.resource_registry = resource_registry

    def generate(self) -> RescueAnalytics:
        incidents = self.registry.list_incidents()
        tasks = tuple(self.task_manager.get_all_tasks().values())
        priorities = {priority.value: 0 for priority in IncidentPriority}
        for incident in incidents:
            priorities[incident.priority.value] = (
                priorities.get(incident.priority.value, 0) + 1
            )

        open_statuses = {
            TaskStatus.CREATED,
            TaskStatus.VALIDATED,
            TaskStatus.PRIORITIZED,
            TaskStatus.READY,
            TaskStatus.ASSIGNED,
            TaskStatus.IN_PROGRESS,
            TaskStatus.BLOCKED,
        }
        open_tasks = sum(task.status in open_statuses for task in tasks)
        completed_tasks = sum(task.status == TaskStatus.COMPLETED for task in tasks)
        failed_tasks = sum(task.status == TaskStatus.FAILED for task in tasks)

        utilization = 0.0
        if self.resource_registry is not None:
            resources = tuple(self.resource_registry.get_all_resources().values())
            assigned = sum(
                resource.status.value in {"assigned", "deployed", "busy"}
                for resource in resources
            )
            utilization = assigned / len(resources) if resources else 0.0

        unverified = sum(
            incident.status
            in {
                IncidentStatus.DETECTED,
                IncidentStatus.UNVERIFIED,
                IncidentStatus.UNDER_REVIEW,
            }
            for incident in incidents
        )
        confirmed = sum(
            incident.status
            in {
                IncidentStatus.CONFIRMED,
                IncidentStatus.PRIORITIZED,
                IncidentStatus.ASSIGNED,
                IncidentStatus.IN_PROGRESS,
            }
            for incident in incidents
        )
        resolved = sum(
            incident.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}
            for incident in incidents
        )
        rejected = sum(
            incident.status == IncidentStatus.REJECTED for incident in incidents
        )

        return RescueAnalytics(
            total_incidents=len(incidents),
            unverified_incidents=unverified,
            confirmed_incidents=confirmed,
            resolved_incidents=resolved,
            rejected_detections=rejected,
            open_tasks=open_tasks,
            completed_tasks=completed_tasks,
            failed_tasks=failed_tasks,
            priority_distribution=priorities,
            resource_utilization=utilization,
        )

    generate_analytics = generate
