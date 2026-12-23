"""Rescue intelligence exceptions."""


class RescueError(RuntimeError):
    """Base rescue operational error."""


class InvalidObservationError(RescueError, ValueError):
    """Raised for malformed observations."""


class IncidentNotFoundError(RescueError, KeyError):
    """Raised when an incident is unknown."""


class InvalidIncidentTransitionError(RescueError):
    """Raised for an invalid incident state transition."""


class ResourceNotFoundError(RescueError, KeyError):
    """Raised when a resource is unknown."""


class ResourceConflictError(RescueError):
    """Raised for conflicting rescue resource assignments."""


class TaskNotFoundError(RescueError, KeyError):
    """Raised when a rescue task is unknown."""


class InvalidTaskTransitionError(RescueError):
    """Raised for an invalid rescue task state transition."""
