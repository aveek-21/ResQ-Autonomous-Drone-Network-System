"""Finite operational states for rescue intelligence."""

from enum import StrEnum


class IncidentType(StrEnum):
    POSSIBLE_SURVIVOR = "possible_survivor"
    CONFIRMED_SURVIVOR = "confirmed_survivor"
    GROUP_OF_PEOPLE = "group_of_people"
    FLOODED_ACCESS_ROUTE = "flooded_access_route"
    BLOCKED_ROAD = "blocked_road"
    DAMAGED_INFRASTRUCTURE = "damaged_infrastructure"
    EVACUATION_LOCATION = "evacuation_location"
    RESCUE_ACCESS_OBSTRUCTION = "rescue_access_obstruction"


class IncidentStatus(StrEnum):
    DETECTED = "detected"
    UNVERIFIED = "unverified"
    UNDER_REVIEW = "under_review"
    CONFIRMED = "confirmed"
    PRIORITIZED = "prioritized"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    UNABLE_TO_RESOLVE = "unable_to_resolve"
    CLOSED = "closed"
    REJECTED = "rejected"


class IncidentPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class ResourceType(StrEnum):
    RESCUE_BOAT = "rescue_boat"
    GROUND_RESCUE_TEAM = "ground_rescue_team"
    MEDICAL_TEAM = "medical_team"
    EVACUATION_TEAM = "evacuation_team"
    SUPPLY_STATION = "supply_station"
    EMERGENCY_SHELTER = "emergency_shelter"
    COMMAND_UNIT = "command_unit"


class ResourceStatus(StrEnum):
    AVAILABLE = "available"
    RESERVED = "reserved"
    ASSIGNED = "assigned"
    DEPLOYED = "deployed"
    BUSY = "busy"
    UNAVAILABLE = "unavailable"
    MAINTENANCE = "maintenance"


class TaskStatus(StrEnum):
    CREATED = "created"
    VALIDATED = "validated"
    PRIORITIZED = "prioritized"
    READY = "ready"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class RecommendationType(StrEnum):
    POSSIBLE_SURVIVOR_DETECTED = "possible_survivor_detected"
    VERIFICATION_REQUIRED = "verification_required"
    HIGH_PRIORITY_INCIDENT = "high_priority_incident"
    SEARCH_COVERAGE_INCOMPLETE = "search_coverage_incomplete"
    RESOURCE_ASSIGNMENT_RECOMMENDED = "resource_assignment_recommended"
    DRONE_REASSIGNMENT_REQUIRED = "drone_reassignment_required"
    ACCESS_ROUTE_OBSTRUCTED = "access_route_obstructed"
    INCIDENT_LOCATION_UPDATED = "incident_location_updated"


class RecommendationStatus(StrEnum):
    CREATED = "created"
    ACKNOWLEDGED = "acknowledged"
    DISMISSED = "dismissed"
    APPROVED = "approved"
    REJECTED = "rejected"
