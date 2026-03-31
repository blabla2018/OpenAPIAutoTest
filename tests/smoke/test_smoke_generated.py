from __future__ import annotations

"""Самый маленький и стабильный smoke-слой проекта."""

import pytest

from tests.helpers import (
    assert_expected_status,
    set_allure_test_metadata,
    skip_if_auth_is_not_configured,
    skip_if_collection_failed,
    smoke_generated_cases,
)


CASES, LOAD_ERROR = smoke_generated_cases()


@pytest.mark.smoke
@pytest.mark.generated
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_smoke_generated(case, api_client):
    """Запускает один smoke-кейс.

    В smoke попадают только самые простые и устойчивые happy-path сценарии,
    чтобы быстро понять: API живо, базовая связка spec -> request -> response работает.
    """

    skip_if_collection_failed(LOAD_ERROR)
    skip_if_auth_is_not_configured()
    set_allure_test_metadata(
        title=f"{case.operation_label} | smoke | valid request with only required inputs",
        runner="tests/smoke/test_smoke_generated.py::test_smoke_generated",
    )
    # Smoke в этом проекте всегда идет с валидной авторизацией.
    response = api_client.request(
        case.method,
        case.path,
        params=case.params,
        headers=case.headers,
        json=case.json_body,
        content_type=case.content_type,
    )
    assert_expected_status(
        actual_status=response.status_code,
        expected_status=case.expected_status,
        title=f"smoke | {case.name}",
        method=case.method,
        path=case.path,
        params=case.params,
        json_body=case.json_body,
        response_text=response.text,
    )
