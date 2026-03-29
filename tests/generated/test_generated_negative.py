from __future__ import annotations

import pytest

from tests.helpers import assert_expected_status, safe_generated_cases, set_allure_test_metadata, skip_if_collection_failed


CASES, LOAD_ERROR = safe_generated_cases("negative")


@pytest.mark.generated
@pytest.mark.negative
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_generated_negative(case, api_client, unauthorized_client):
    skip_if_collection_failed(LOAD_ERROR)
    set_allure_test_metadata(
        title=f"{case.operation_label} | {case.name}",
        runner="tests/generated/test_generated_negative.py::test_generated_negative",
    )
    client = api_client if case.requires_auth else unauthorized_client

    request_kwargs = {
        "params": case.params,
        "headers": case.headers,
        "content_type": case.content_type,
    }
    if case.content_type == "text/plain":
        request_kwargs["data"] = case.json_body
    else:
        request_kwargs["json"] = case.json_body

    response = client.request(case.method, case.path, **request_kwargs)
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
