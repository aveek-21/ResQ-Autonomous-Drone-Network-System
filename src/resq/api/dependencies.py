"""Shared GCS application state and dependency helpers."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request
from passlib.context import CryptContext

from resq.api.operator_store import OperatorStore
from resq.api.websocket import WebSocketHub
from resq.integration.manager import IntegrationManager
from resq.rescue.analytics import RescueAnalyticsService
from resq.rescue.registry import IncidentRegistry
from resq.rescue.resources import RescueResourceRegistry
from resq.rescue.tasks import RescueTaskManager

password_context = CryptContext(schemes=["argon2"], deprecated="auto")


class GCSState:
    def __init__(
        self,
        engine=None,
        *,
        operating_mode: str = "simulation",
        websocket_hub: WebSocketHub | None = None,
        database_path: str = ":memory:",
    ) -> None:
        self.engine = engine
        self.operating_mode = operating_mode
        self.websocket_hub = websocket_hub or WebSocketHub()
        self.incidents = IncidentRegistry()
        self.resources = RescueResourceRegistry()
        self.tasks = RescueTaskManager()
        self.rescue_analytics = RescueAnalyticsService(
            self.incidents,
            self.tasks,
            self.resources,
        )
        self.telemetry_history: dict[str, deque] = {}
        self.camera_streams: dict[str, dict[str, Any]] = {}
        self.alerts: dict[str, dict[str, Any]] = {}
        self.audit: deque[dict[str, Any]] = deque(maxlen=10000)
        self.operator_store = OperatorStore(database_path)
        self.operators = self.operator_store.load_operators()
        self.sessions: dict[str, str] = {}
        self.mode_changed_at = datetime.now(UTC)
        self.integration = IntegrationManager()

    def bootstrap_operator(
        self,
        operator_id: str,
        password: str,
        role: str = "administrator",
    ) -> None:
        if len(password) < 12:
            raise ValueError("Bootstrap password must contain at least 12 characters.")
        operator = {
            "operator_id": operator_id,
            "role": role,
            "password_hash": password_context.hash(password),
            "disabled": False,
        }
        self.operator_store.save_operator(operator)
        self.operators[operator_id] = operator

    def authenticate(self, operator_id: str, password: str) -> str | None:
        operator = self.operators.get(operator_id)
        if not operator or operator["disabled"]:
            return None
        if not password_context.verify(password, operator["password_hash"]):
            return None
        token = uuid4().hex
        self.sessions[token] = operator_id
        return token

    def get_operator(self, token: str) -> dict[str, Any]:
        operator_id = self.sessions.get(token)
        operator = self.operators.get(operator_id or "")
        if operator is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return operator

    def require_role(self, token: str, permitted: set[str]) -> dict[str, Any]:
        operator = self.get_operator(token)
        role = operator["role"]
        if role == "administrator":
            return operator
        if role not in permitted:
            raise HTTPException(
                status_code=403, detail="Insufficient operator permission."
            )
        return operator

    def record_audit(
        self,
        operator_id: str,
        action: str,
        target_entity: str,
        outcome: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = {
            "event_id": uuid4().hex,
            "operator_id": operator_id,
            "action": action,
            "target_entity": target_entity,
            "timestamp": datetime.now(UTC),
            "outcome": outcome,
            "metadata": metadata or {},
        }
        self.audit.append(record)
        return record


def get_gcs(request: Request) -> GCSState:
    return request.app.state.gcs
