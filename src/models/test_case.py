from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ApiCase:
    name: str
    method: str
    path: str
    operation_label: str | None = None
    params: dict[str, Any] | None = None
    headers: dict[str, str] | None = None
    json_body: Any | None = None
    requires_auth: bool = False
    expected_status: int = 200
    operation_id: str | None = None
    tags: list[str] = field(default_factory=list)
    content_type: str | None = "application/json"
    expected_required_fields: list[str] = field(default_factory=list)
    response_schema: dict[str, Any] | None = None

    @property
    def id(self) -> str:
        operation = self.operation_label or self.operation_id or f"{self.method} {self.path}"
        return f"{operation} :: {self.name}"
