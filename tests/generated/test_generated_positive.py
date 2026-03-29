from __future__ import annotations

import pytest

from tests.helpers import assert_expected_status, safe_generated_cases, set_allure_test_metadata, skip_if_collection_failed


CASES, LOAD_ERROR = safe_generated_cases("positive")


@pytest.mark.generated
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_generated_positive(case, api_client, unauthorized_client, response_validator):
    skip_if_collection_failed(LOAD_ERROR)
    set_allure_test_metadata(
        title=f"{case.operation_label} | {case.name}",
        runner="tests/generated/test_generated_positive.py::test_generated_positive",
    )
    client = api_client if case.requires_auth else unauthorized_client
    response = client.request(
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
        title=case.name,
        method=case.method,
        path=case.path,
        params=case.params,
        json_body=case.json_body,
        response_text=response.text,
    )

    if case.response_schema and response.headers.get("Content-Type", "").startswith("application/json"):
        response_validator.assert_http_response(
            response=response,
            response_schema=case.response_schema,
            required_fields=case.expected_required_fields,
        )
