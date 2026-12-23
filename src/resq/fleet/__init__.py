"""Multi-drone fleet coordination package."""

from resq.fleet.allocator import (
    GreedyTaskAllocator,
    TaskAllocationResult,
    TaskAllocator,
)
from resq.fleet.analytics import FleetAnalyticsService
from resq.fleet.collision import (
    CollisionAssessment,
    CollisionAvoidance,
    CollisionRiskEvent,
)
from resq.fleet.events import FleetEventRecorder
from resq.fleet.health import FleetHealthMonitor
from resq.fleet.manager import FleetManager
from resq.fleet.models import (
    DroneAvailability,
    DroneFleetRecord,
    FleetEvent,
    FleetEventType,
    FleetSnapshot,
    FleetStatus,
)
from resq.fleet.reassignment import MissionReassignmentService
from resq.fleet.scheduler import FleetScheduler, MissionPriority, ScheduledMission
from resq.fleet.search import (
    CoordinatedSearchPlanner,
    SearchPattern,
    SearchPlan,
)
from resq.fleet.separation import SeparationCalculator
from resq.fleet.zones import (
    OperationalZone,
    RectangularZone,
    ZoneAssignment,
    ZoneManager,
    ZoneShape,
    ZoneStatus,
)

__all__ = [
    "CollisionAssessment",
    "CollisionAvoidance",
    "CollisionRiskEvent",
    "CoordinatedSearchPlanner",
    "DroneAvailability",
    "DroneFleetRecord",
    "FleetAnalyticsService",
    "FleetEvent",
    "FleetEventRecorder",
    "FleetEventType",
    "FleetHealthMonitor",
    "FleetManager",
    "FleetScheduler",
    "FleetSnapshot",
    "FleetStatus",
    "GreedyTaskAllocator",
    "MissionPriority",
    "MissionReassignmentService",
    "OperationalZone",
    "RectangularZone",
    "ScheduledMission",
    "SearchPattern",
    "SearchPlan",
    "SeparationCalculator",
    "TaskAllocationResult",
    "TaskAllocator",
    "ZoneAssignment",
    "ZoneManager",
    "ZoneShape",
    "ZoneStatus",
]
