from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import pytest

from src.config.runtime_settings import (
    DEFAULT_AUTH_HEADER_NAME,
    DEFAULT_AUTH_SCHEME,
    DEFAULT_BASE_URL,
    DEFAULT_SPEC_SOURCE,
)
from src.generators.case_generator import CaseGenerator
from src.generators.negative_case_generator import NegativeCaseGenerator
from src.generators.openapi_loader import OpenApiLoader, OpenApiOperation
from src.models.test_case import ApiCase

try:  # pragma: no cover - optional integration
    import allure
except ImportError:  # pragma: no cover - optional integration
    allure = None


@dataclass(frozen=True)
class RuntimeSettings:
    spec_source: str = os.getenv("OPENAPI_SPEC_SOURCE", DEFAULT_SPEC_SOURCE)
    base_url: str = os.getenv("API_BASE_URL", DEFAULT_BASE_URL)
    strict_auth_expected: bool = os.getenv("STRICT_AUTH_EXPECTED", "false").lower() == "true"


@lru_cache(maxsize=1)
def load_spec_bundle() -> tuple[dict[str, Any], list[OpenApiOperation], RuntimeSettings]:
    settings = RuntimeSettings()
    loader = OpenApiLoader(settings.spec_source)
    spec = loader.load()
    operations = loader.iter_operations(spec)
    return spec, operations, settings


def safe_generated_cases(kind: str) -> tuple[list[ApiCase], str | None]:
    try:
        _, operations, _ = load_spec_bundle()
    except Exception as exc:  # pragma: no cover - defensive collection fallback
        return [], str(exc)
    operations = [operation for operation in operations if operation.auth_supported_by(available_auth_schemes())]

    if kind == "positive":
        return CaseGenerator().generate(operations), None
    if kind == "negative":
        return NegativeCaseGenerator().generate(operations), None
    raise ValueError(f"Unsupported case kind: {kind}")


def filter_cases_by_tag(cases: list[ApiCase], tag: str) -> list[ApiCase]:
    return [case for case in cases if tag in case.tags]


REQRES_SMOKE_OPERATION_LABELS = {
    "GET /api/users",
    "GET /api/unknown",
    "GET /templates",
}


def smoke_generated_cases() -> tuple[list[ApiCase], str | None]:
    cases, load_error = safe_generated_cases("positive")
    if load_error:
        return [], load_error
    selected = [
        case
        for case in cases
        if case.operation_label in REQRES_SMOKE_OPERATION_LABELS and case.name == "positive | valid request with only required inputs"
    ]
    return selected, None


def auth_required_operations() -> tuple[list[OpenApiOperation], RuntimeSettings, str | None]:
    try:
        _, operations, settings = load_spec_bundle()
    except Exception as exc:  # pragma: no cover - defensive collection fallback
        return [], RuntimeSettings(), str(exc)
    filtered = [
        operation
        for operation in operations
        if operation.requires_auth and operation.auth_supported_by(available_auth_schemes())
    ]
    return filtered, settings, None


@lru_cache(maxsize=1)
def load_schemathesis_bundle() -> tuple[Any | None, list[Any], str | None]:
    try:
        import schemathesis
    except ImportError as exc:  # pragma: no cover
        return None, [], str(exc)

    spec_source = RuntimeSettings().spec_source
    candidates = []
    if spec_source.startswith(("http://", "https://")):
        candidates.append(lambda: schemathesis.openapi.from_url(spec_source))
    else:
        candidates.extend(
            [
                lambda: schemathesis.openapi.from_path(spec_source),
                lambda: schemathesis.openapi.from_file(spec_source),
            ]
        )

    last_error: str | None = None
    for loader in candidates:
        try:
            schema = loader()
            operations = [
                operation
                for operation in (result.ok() for result in schema.get_all_operations())
                if operation_auth_supported_by_available_schemes(operation)
            ]
            return schema, operations, None
        except Exception as exc:  # pragma: no cover
            last_error = str(exc)
    return None, [], last_error or "Unable to load Schemathesis schema"


def available_auth_schemes() -> set[str]:
    token = os.getenv("API_TOKEN")
    if not token:
        return set()
    header_name = os.getenv("AUTH_HEADER_NAME", DEFAULT_AUTH_HEADER_NAME).strip().lower()
    scheme = os.getenv("AUTH_SCHEME", DEFAULT_AUTH_SCHEME).strip().lower()
    supported: set[str] = set()
    if header_name == "x-api-key":
        supported.add("ApiKeyAuth")
    if header_name == "authorization" and scheme == "bearer":
        supported.add("BearerAuth")
    return supported


def operation_auth_supported_by_available_schemes(operation: Any) -> bool:
    raw = getattr(getattr(operation, "definition", None), "raw", {}) or {}
    root = getattr(getattr(operation, "schema", None), "raw_schema", {}) or {}
    security = raw.get("security", root.get("security", []))
    if not security:
        return True
    available = available_auth_schemes()
    if not available:
        return False
    requirements = [set(requirement) for requirement in security if requirement]
    return any(requirement.issubset(available) for requirement in requirements)


def is_simple_positive_operation(operation: Any) -> bool:
    if getattr(operation, "path_parameters", None) and len(operation.path_parameters) > 0:
        return False
    method = getattr(operation, "method", "").upper()
    if method in {"PUT", "PATCH", "DELETE"}:
        return False
    label = getattr(operation, "label", "")
    if method == "POST" and "update" in label.lower():
        return False
    return True


def skip_if_collection_failed(reason: str | None) -> None:
    if reason:
        pytest.skip(f"OpenAPI spec could not be loaded during collection: {reason}")


def _pretty_payload(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, (bytes, bytearray)):
        return repr(value)
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
    except TypeError:
        return repr(value)


def compact_exception_message(exc: Exception) -> str:
    lines = [line.rstrip() for line in str(exc).splitlines()]
    if not lines:
        return exc.__class__.__name__

    trimmed: list[str] = []
    stop_markers = ("Schema at ", "Value:", "Falsifying example:", "// Output truncated")
    for line in lines:
        stripped = line.strip()
        if any(stripped.startswith(marker) for marker in stop_markers):
            break
        if stripped:
            trimmed.append(stripped)

    if not trimmed:
        trimmed = [lines[0].strip() or exc.__class__.__name__]
    return "\n".join(trimmed)


def build_failure_message(
    *,
    title: str,
    method: str,
    path: str,
    expected_status: int,
    actual_status: int,
    params: Any = None,
    json_body: Any = None,
    data_body: Any = None,
    response_text: str = "",
) -> str:
    body_label = "json_body" if json_body is not None else "data_body"
    body_value = json_body if json_body is not None else data_body
    lines = [
        title,
        f"request: {method.upper()} {path}",
        f"params: {_pretty_payload(params)}",
        f"{body_label}: {_pretty_payload(body_value)}",
        f"expected_status: {expected_status}",
        f"actual_status: {actual_status}",
        f"response_body: {response_text or '<empty>'}",
    ]
    return "\n".join(lines)


def build_schemathesis_failure_message(
    *,
    title: str,
    operation_label: str,
    path_params: Any = None,
    query: Any = None,
    headers: Any = None,
    body: Any = None,
    expected: str,
    actual_status: int,
    response_text: str = "",
    details: str | None = None,
) -> str:
    lines = [
        title,
        f"operation: {operation_label}",
        f"path_params: {_pretty_payload(path_params)}",
        f"query: {_pretty_payload(query)}",
        f"request_body: {_pretty_payload(body)}",
        f"expected: {expected}",
        f"actual_status: {actual_status}",
        f"response_body: {response_text or '<empty>'}",
    ]
    if details:
        lines.append(f"details: {details}")
    if headers:
        lines.append(f"request_headers: {_pretty_payload(headers)}")
    return "\n".join(lines)


def assert_expected_status(
    *,
    actual_status: int,
    expected_status: int,
    title: str,
    method: str,
    path: str,
    params: Any = None,
    json_body: Any = None,
    data_body: Any = None,
    response_text: str = "",
) -> None:
    if actual_status != expected_status:
        raise AssertionError(
            build_failure_message(
                title=title,
                method=method,
                path=path,
                expected_status=expected_status,
                actual_status=actual_status,
                params=params,
                json_body=json_body,
                data_body=data_body,
                response_text=response_text,
            )
        )


def set_allure_test_metadata(*, title: str, runner: str) -> None:
    if allure is None:
        return
    allure.dynamic.title(title)
    allure.dynamic.description(f"Runner: `{runner}`")
