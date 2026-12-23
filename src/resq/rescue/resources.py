"""Rescue resource registry and suitability recommendations."""

from __future__ import annotations

import math

from resq.rescue.enums import ResourceStatus, ResourceType
from resq.rescue.exceptions import ResourceConflictError, ResourceNotFoundError
from resq.rescue.models import RescueResource
from resq.simulation.drones.state import Vector3D


class RescueResourceRegistry:
    def __init__(self) -> None:
        self._resources: dict[str, RescueResource] = {}

    def register_resource(
        self,
        resource_id: str,
        resource_type: ResourceType,
        *,
        position: Vector3D | None = None,
        capabilities: tuple[str, ...] = (),
        status: ResourceStatus = ResourceStatus.AVAILABLE,
        metadata: dict | None = None,
    ) -> RescueResource:
        if resource_id in self._resources:
            raise ValueError(f"Resource already exists: {resource_id}")
        resource = RescueResource(
            resource_id=resource_id,
            resource_type=resource_type,
            position=position,
            capabilities=capabilities,
            status=status,
            metadata=metadata or {},
        )
        self._resources[resource_id] = resource
        return resource

    register = register_resource

    def get_resource(self, resource_id: str) -> RescueResource:
        if resource_id not in self._resources:
            raise ResourceNotFoundError(f"Resource not found: {resource_id}")
        return self._resources[resource_id]

    get = get_resource

    def get_all_resources(self) -> dict[str, RescueResource]:
        return self._resources.copy()

    def get_available_resources(self) -> dict[str, RescueResource]:
        return {
            key: resource
            for key, resource in self._resources.items()
            if resource.status == ResourceStatus.AVAILABLE
        }

    def update_status(
        self,
        resource_id: str,
        status: ResourceStatus,
    ) -> RescueResource:
        resource = self.get_resource(resource_id)
        updated = resource.model_copy(update={"status": status})
        self._resources[resource_id] = updated
        return updated

    def assign(
        self,
        resource_id: str,
        incident_id: str,
        task_id: str | None = None,
    ) -> RescueResource:
        resource = self.get_resource(resource_id)
        if resource.status not in {
            ResourceStatus.AVAILABLE,
            ResourceStatus.RESERVED,
        }:
            raise ResourceConflictError(
                f"Resource {resource_id} is not available for assignment."
            )
        task_ids = resource.assigned_task_ids
        if task_id is not None:
            task_ids = tuple(sorted(set(task_ids) | {task_id}))
        updated = resource.model_copy(
            update={
                "status": ResourceStatus.ASSIGNED,
                "assigned_incident_id": incident_id,
                "assigned_task_ids": task_ids,
            }
        )
        self._resources[resource_id] = updated
        return updated

    assign_resource = assign

    def reserve(self, resource_id: str) -> RescueResource:
        return self.update_status(resource_id, ResourceStatus.RESERVED)

    def release(self, resource_id: str) -> RescueResource:
        resource = self.get_resource(resource_id)
        updated = resource.model_copy(
            update={
                "status": ResourceStatus.AVAILABLE,
                "assigned_incident_id": None,
                "assigned_task_ids": (),
            }
        )
        self._resources[resource_id] = updated
        return updated

    release_resource = release

    def find_suitable(
        self,
        incident_position: Vector3D | None = None,
        required_capabilities: tuple[str, ...] = (),
        resource_type: ResourceType | None = None,
    ) -> tuple[tuple[float, RescueResource], ...]:
        candidates: list[tuple[float, RescueResource]] = []
        required = set(required_capabilities)
        for resource in self.get_available_resources().values():
            if resource_type is not None and resource.resource_type != resource_type:
                continue
            if not required.issubset(set(resource.capabilities)):
                continue
            distance = 0.0
            if incident_position is not None and resource.position is not None:
                distance = math.sqrt(
                    (incident_position.x - resource.position.x) ** 2
                    + (incident_position.y - resource.position.y) ** 2
                )
            candidates.append((distance, resource))
        return tuple(
            sorted(candidates, key=lambda item: (item[0], item[1].resource_id))
        )
