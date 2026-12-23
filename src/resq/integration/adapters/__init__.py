"""Concrete external vehicle adapters."""

from resq.integration.adapters.base import ExternalAdapterBase
from resq.integration.adapters.mock import MockPX4Adapter

__all__ = ["ExternalAdapterBase", "MockPX4Adapter"]
