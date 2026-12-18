class ResQError(Exception):
    """Base exception for the ResQ application."""


class ConfigurationError(ResQError):
    """Raised when application configuration is invalid."""


class SimulationError(ResQError):
    """Raised when a simulation operation fails."""


class SafetyError(ResQError):
    """Raised when a safety requirement is violated."""


class NavigationError(ResQError):
    """Raised when a navigation operation fails."""


class PerceptionError(ResQError):
    """Raised when an AI perception operation fails."""
