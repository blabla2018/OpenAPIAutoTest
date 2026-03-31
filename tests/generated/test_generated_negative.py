from __future__ import annotations

"""Исполнение детерминированных негативных кейсов."""

import pytest

from tests.helpers import (
    assert_expected_status,
    safe_generated_cases,
    set_allure_test_metadata,
    skip_if_auth_is_not_configured,
    skip_if_collection_failed,
)


CASES, LOAD_ERROR = safe_generated_cases("negative")


@pytest.mark.generated
@pytest.mark.negative
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_generated_negative(case, api_client):
    """Запускает один негативный generated-кейс."""

    skip_if_collection_failed(LOAD_ERROR)
    skip_if_auth_is_not_configured()
    set_allure_test_metadata(
        title=f"{case.operation_label} | {case.name}",
        runner="tests/generated/test_generated_negative.py::test_generated_negative",
    )

    # Собираем payload запроса в том виде, в котором он реально уйдет в API.
    request_kwargs = {
        "params": case.params,
        "headers": case.headers,
        "content_type": case.content_type,
    }
    if case.content_type == "text/plain":
        request_kwargs["data"] = case.json_body
    else:
        request_kwargs["json"] = case.json_body

    # Даже negative input-validation кейсы в этом проекте идут с валидной авторизацией.
    response = api_client.request(case.method, case.path, **request_kwargs)
    assert_expected_status(
        actual_status=response.status_code,
        expected_status=case.expected_status,
        title=case.name,
        method=case.method,
        path=case.path,
        params=case.params,
        json_body=request_kwargs.get("json"),
        data_body=request_kwargs.get("data"),
        response_text=response.text,
    )
