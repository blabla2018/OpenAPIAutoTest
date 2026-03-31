from __future__ import annotations

"""Вспомогательные функции для честной и надежной тестовой архитектуры.

Этот модуль обслуживает только те слои, которые считаются надежными:
- smoke;
- generated positive для stateless-операций;
- generated negative;
- auth-negative;
- workflow / factories.
"""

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
    """Runtime-настройки, с которыми текущий запуск тестов работает прямо сейчас."""

    spec_source: str = os.getenv("OPENAPI_SPEC_SOURCE", DEFAULT_SPEC_SOURCE)
    base_url: str = os.getenv("API_BASE_URL", DEFAULT_BASE_URL)
    strict_auth_expected: bool = os.getenv("STRICT_AUTH_EXPECTED", "false").lower() == "true"


@lru_cache(maxsize=1)
def load_spec_bundle() -> tuple[dict[str, Any], list[OpenApiOperation], RuntimeSettings]:
    """Загружает spec один раз и кеширует результат на весь тестовый сеанс."""

    settings = RuntimeSettings()
    loader = OpenApiLoader(settings.spec_source)
    spec = loader.load()
    operations = loader.iter_operations(spec)
    return spec, operations, settings


def safe_generated_cases(kind: str) -> tuple[list[ApiCase], str | None]:
    """Безопасно строит generated-кейсы, не роняя collection при ошибке загрузки spec."""

    try:
        _, operations, _ = load_spec_bundle()
    except Exception as exc:  # pragma: no cover - defensive collection fallback
        return [], str(exc)
    # Генерируем только те auth-операции, которые вообще можем покрыть текущими токенами.
    operations = [operation for operation in operations if operation.auth_supported_by(available_auth_schemes())]

    if kind == "positive":
        return CaseGenerator().generate(operations), None
    if kind == "negative":
        return NegativeCaseGenerator().generate(operations), None
    raise ValueError(f"Unsupported case kind: {kind}")


def filter_cases_by_tag(cases: list[ApiCase], tag: str) -> list[ApiCase]:
    """Оставляет только кейсы с нужным OpenAPI-тегом."""

    return [case for case in cases if tag in case.tags]


REQRES_SMOKE_OPERATION_LABELS = {
    "GET /api/users",
    "GET /api/unknown",
    "GET /templates",
}


def smoke_generated_cases() -> tuple[list[ApiCase], str | None]:
    """Возвращает маленький и стабильный поднабор generated positive кейсов."""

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
    """Возвращает все операции для auth-negative слоя.

    В честной архитектуре этого проекта auth-negative считается отдельным
    системным правилом: любой endpoint должен быть проверен без токена,
    с невалидным токеном и с пустым токеном.
    """

    try:
        _, operations, settings = load_spec_bundle()
    except Exception as exc:  # pragma: no cover - defensive collection fallback
        return [], RuntimeSettings(), str(exc)
    return operations, settings, None


def available_auth_schemes() -> set[str]:
    """Определяет, какие схемы авторизации реально доступны в текущем запуске."""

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


def skip_if_auth_is_not_configured() -> None:
    """Пропускает non-auth-negative слои, если не задан валидный токен."""

    if not os.getenv("API_TOKEN"):
        pytest.skip("API_TOKEN is not configured. All non-auth-negative tests in this project require valid authorization.")


def skip_if_collection_failed(reason: str | None) -> None:
    """Переводит ошибки загрузки спеки в понятный pytest.skip."""

    if reason:
        pytest.skip(f"OpenAPI spec could not be loaded during collection: {reason}")


def _pretty_payload(value: Any) -> str:
    """Превращает payload в человекочитаемый текст для сообщения об ошибке."""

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
    """Собирает понятное сообщение об ошибке для generated/smoke-тестов."""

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
    """Проверяет статус-код и бросает понятное AssertionError при расхождении."""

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
    """Подмешивает в Allure красивый title и ссылку на функцию-раннер."""

    if allure is None:
        return
    allure.dynamic.title(title)
    allure.dynamic.description(f"Runner: `{runner}`")
