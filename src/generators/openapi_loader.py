from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
import yaml
from openapi_spec_validator import validate_spec


HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


@dataclass
class OpenApiOperation:
    path: str
    method: str
    definition: dict[str, Any]
    path_item: dict[str, Any]
    root_spec: dict[str, Any]

    @property
    def operation_id(self) -> str:
        return self.definition.get("operationId", f"{self.method}_{self.path}")

    @property
    def tags(self) -> list[str]:
        return list(self.definition.get("tags", []))

    @property
    def security(self) -> list[dict[str, Any]]:
        return self.definition.get("security", self.root_spec.get("security", []))

    @property
    def requires_auth(self) -> bool:
        return bool(self.security)

    @property
    def security_requirements(self) -> list[set[str]]:
        requirements: list[set[str]] = []
        for requirement in self.security:
            if requirement:
                requirements.append(set(requirement))
        return requirements

    def auth_supported_by(self, available_schemes: set[str]) -> bool:
        if not self.requires_auth:
            return True
        if not available_schemes:
            return False
        return any(requirement.issubset(available_schemes) for requirement in self.security_requirements)

    @property
    def parameters(self) -> list[dict[str, Any]]:
        merged = []
        merged.extend(self.path_item.get("parameters", []))
        merged.extend(self.definition.get("parameters", []))
        return [self.resolve_schema(deepcopy(parameter)) for parameter in merged]

    @property
    def request_body(self) -> dict[str, Any] | None:
        body = self.definition.get("requestBody")
        if not body:
            return None
        return self.resolve_schema(deepcopy(body))

    @cached_property
    def success_response(self) -> tuple[int, dict[str, Any]] | None:
        responses = self.definition.get("responses", {})
        numeric = sorted((int(code), item) for code, item in responses.items() if code.isdigit() and code.startswith("2"))
        if numeric:
            code, item = numeric[0]
            return code, self.resolve_schema(deepcopy(item))
        return None

    @cached_property
    def response_schema(self) -> dict[str, Any] | None:
        response = self.success_response
        if not response:
            return None
        _, definition = response
        content = definition.get("content", {})
        if not content:
            return None
        media_type = content.get("application/json") or next(iter(content.values()))
        schema = media_type.get("schema")
        if not schema:
            return None
        return self.resolve_schema(deepcopy(schema))

    def error_status(self, preferred: int | None = None) -> int:
        responses = self.definition.get("responses", {})
        if preferred is not None and str(preferred) in responses:
            return preferred
        numeric = sorted(int(code) for code in responses if code.isdigit() and code.startswith("4"))
        if numeric:
            return numeric[0]
        return preferred or 400

    def resolve_schema(self, node: Any) -> Any:
        if isinstance(node, list):
            return [self.resolve_schema(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            ref = node["$ref"]
            if not ref.startswith("#/"):
                raise ValueError(f"Only local refs are supported, got: {ref}")
            current: Any = self.root_spec
            for part in ref[2:].split("/"):
                current = current[part]
            merged = deepcopy(current)
            overlay = {key: value for key, value in node.items() if key != "$ref"}
            merged.update(overlay)
            return self.resolve_schema(merged)
        return {key: self.resolve_schema(value) for key, value in node.items()}


class OpenApiLoader:
    def __init__(self, source: str) -> None:
        self.source = source

    def load(self) -> dict[str, Any]:
        if self._looks_like_url(self.source):
            response = requests.get(self.source, timeout=30)
            response.raise_for_status()
            data = response.json() if self.source.endswith(".json") else yaml.safe_load(response.text)
        else:
            raw = Path(self.source).read_text(encoding="utf-8")
            data = json.loads(raw) if self.source.endswith(".json") else yaml.safe_load(raw)
        validate_spec(data)
        return data

    def iter_operations(self, spec: dict[str, Any]) -> list[OpenApiOperation]:
        operations: list[OpenApiOperation] = []
        for path, path_item in spec.get("paths", {}).items():
            for method, definition in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                operations.append(
                    OpenApiOperation(
                        path=path,
                        method=method.upper(),
                        definition=definition,
                        path_item=path_item,
                        root_spec=spec,
                    )
                )
        return operations

    @staticmethod
    def default_base_url(spec: dict[str, Any], fallback: str) -> str:
        servers = spec.get("servers", [])
        if not servers:
            return fallback
        server_url = servers[0].get("url")
        if not server_url:
            return fallback
        if server_url.startswith("http"):
            return server_url
        parsed = urlparse(fallback)
        return f"{parsed.scheme}://{parsed.netloc}{server_url}"

    @staticmethod
    def _looks_like_url(source: str) -> bool:
        return source.startswith("http://") or source.startswith("https://")
