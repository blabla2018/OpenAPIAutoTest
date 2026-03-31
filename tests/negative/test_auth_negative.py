from __future__ import annotations

"""Негативные тесты авторизации для защищенных endpoint-ов."""

from typing import Any

import pytest

from src.generators.case_generator import CaseGenerator
from tests.helpers import auth_required_operations, set_allure_test_metadata, skip_if_collection_failed


OPERATIONS, SETTINGS, LOAD_ERROR = auth_required_operations()
PARAM_OPERATIONS = OPERATIONS or [None]
CASE_GENERATOR = CaseGenerator()


def _materialize_request(operation) -> dict[str, Any]:
    """Собирает минимально валидный запрос для auth-проверки.

    Здесь нас интересует не бизнес-логика body, а только сам факт:
    endpoint требует корректную авторизацию или нет.
    """

    params, _, path_values = CASE_GENERATOR._build_params(operation.parameters)
    path = operation.path.format(**path_values)
    body, _ = CASE_GENERATOR._build_bodies(operation)

    request_kwargs: dict[str, Any] = {
        "method": operation.method,
        "path": path,
        "params": params or None,
        "headers": None,
        "json": None,
        "data": None,
        "content_type": None,
    }

    request_body = operation.request_body
    if request_body:
        content = request_body.get("content", {})
        if "application/json" in content:
            request_kwargs["json"] = body
            request_kwargs["content_type"] = "application/json"
        elif "application/octet-stream" in content:
            request_kwargs["data"] = b"binary-placeholder"
            request_kwargs["content_type"] = "application/octet-stream"
        else:
            first_content_type = next(iter(content), None)
            if first_content_type:
                request_kwargs["data"] = body
                request_kwargs["content_type"] = first_content_type

    return request_kwargs


def _call(client, operation):
    """Отправляет заранее материализованный запрос через нужный клиент."""

    request = _materialize_request(operation)
    return client.request(
        request["method"],
        request["path"],
        params=request["params"],
        headers=request["headers"],
        json=request["json"],
        data=request["data"],
        content_type=request["content_type"],
    )


def _assert_auth_required(response, operation, auth_case: str) -> None:
    """Проверяет, что endpoint действительно отвергает неправильную авторизацию."""

    assert response.status_code == 401, (
        f"{operation.method} {operation.path} should reject `{auth_case}` with 401, "
        f"but returned {response.status_code}. Response body: {response.text}"
    )


def _skip_if_no_auth_operations(operation) -> None:
    """Пропускает auth-слой, если под текущую конфигурацию нет совместимых операций."""

    if operation is None:
        pytest.skip("No auth-protected operations are compatible with the current spec/auth configuration.")


@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.parametrize(
    "operation",
    PARAM_OPERATIONS,
    ids=lambda operation: (
        f"{operation.method} {operation.path} :: auth negative :: missing token returns 401"
        if operation is not None
        else "auth negative :: no compatible operations"
    ),
)
def test_missing_token_returns_401(operation, unauthorized_client):
    """Проверяет, что endpoint отвечает 401 без токена."""

    skip_if_collection_failed(LOAD_ERROR)
    _skip_if_no_auth_operations(operation)
    set_allure_test_metadata(
        title=f"{operation.method} {operation.path} | auth negative | missing token returns 401",
        runner="tests/negative/test_auth_negative.py::test_missing_token_returns_401",
    )
    if not SETTINGS.strict_auth_expected:
        pytest.skip("STRICT_AUTH_EXPECTED=false; public demo APIs often do not enforce auth strictly.")
    response = _call(unauthorized_client, operation)
    _assert_auth_required(response, operation, "missing token")


@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.parametrize(
    "operation",
    PARAM_OPERATIONS,
    ids=lambda operation: (
        f"{operation.method} {operation.path} :: auth negative :: invalid token returns 401"
        if operation is not None
        else "auth negative :: no compatible operations"
    ),
)
def test_invalid_token_returns_401(operation, invalid_token_client):
    """Проверяет, что endpoint отвечает 401 с невалидным токеном."""

    skip_if_collection_failed(LOAD_ERROR)
    _skip_if_no_auth_operations(operation)
    set_allure_test_metadata(
        title=f"{operation.method} {operation.path} | auth negative | invalid token returns 401",
        runner="tests/negative/test_auth_negative.py::test_invalid_token_returns_401",
    )
    if not SETTINGS.strict_auth_expected:
        pytest.skip("STRICT_AUTH_EXPECTED=false; public demo APIs often do not enforce auth strictly.")
    response = _call(invalid_token_client, operation)
    _assert_auth_required(response, operation, "invalid token")


@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.parametrize(
    "operation",
    PARAM_OPERATIONS,
    ids=lambda operation: (
        f"{operation.method} {operation.path} :: auth negative :: empty token returns 401"
        if operation is not None
        else "auth negative :: no compatible operations"
    ),
)
def test_empty_token_returns_401(operation, empty_token_client):
    """Проверяет, что endpoint отвечает 401 с пустым токеном."""

    skip_if_collection_failed(LOAD_ERROR)
    _skip_if_no_auth_operations(operation)
    set_allure_test_metadata(
        title=f"{operation.method} {operation.path} | auth negative | empty token returns 401",
        runner="tests/negative/test_auth_negative.py::test_empty_token_returns_401",
    )
    if not SETTINGS.strict_auth_expected:
        pytest.skip("STRICT_AUTH_EXPECTED=false; public demo APIs often do not enforce auth strictly.")
    response = _call(empty_token_client, operation)
    _assert_auth_required(response, operation, "empty token")
