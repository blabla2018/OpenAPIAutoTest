from __future__ import annotations

import os

import pytest
from hypothesis import HealthCheck, given, note, settings
from hypothesis.errors import FailedHealthCheck, InvalidArgument, Unsatisfiable
from hypothesis import strategies as st

from tests.helpers import (
    build_schemathesis_failure_message,
    compact_exception_message,
    is_simple_positive_operation,
    load_schemathesis_bundle,
    set_allure_test_metadata,
    skip_if_collection_failed,
)


pytestmark = [pytest.mark.generated, pytest.mark.contract, pytest.mark.property]

SCHEMA, OPERATIONS, LOAD_ERROR = load_schemathesis_bundle()
POSITIVE_OPERATIONS = [operation for operation in OPERATIONS if is_simple_positive_operation(operation)]
NEGATIVE_OPERATIONS = OPERATIONS

POSITIVE_EXAMPLES = int(os.getenv("SCHEMATHESIS_POSITIVE_EXAMPLES", "1"))
NEGATIVE_EXAMPLES = int(os.getenv("SCHEMATHESIS_NEGATIVE_EXAMPLES", "1"))


def _merge_headers(case, api_client) -> dict[str, str]:
    headers = dict(getattr(case, "headers", {}) or {})
    headers.update(api_client.default_headers)
    return headers


def _documented_for_validation(operation, response_status: int) -> bool:
    responses = getattr(operation.definition, "raw", {}).get("responses", {})
    return str(response_status) in responses or "default" in responses


def _validate_documented_response(operation, response, case) -> None:
    try:
        operation.validate_response(response, case=case)
    except Exception as exc:
        if exc.__class__.__name__ == "MalformedJson":
            if response.text == "":
                raise AssertionError(
                    build_schemathesis_failure_message(
                        title="schemathesis documented response validation failed",
                        operation_label=operation.label,
                        path_params=getattr(case, "path_parameters", None),
                        query=getattr(case, "query", None),
                        headers=getattr(case, "headers", None),
                        body=getattr(case, "body", None),
                        expected="non-empty response body for documented JSON response",
                        actual_status=response.status_code,
                        response_text=response.text,
                        details="Response declared as JSON but returned an empty body.",
                    )
                )
            return
        raise AssertionError(
            build_schemathesis_failure_message(
                title="schemathesis documented response validation failed",
                operation_label=operation.label,
                path_params=getattr(case, "path_parameters", None),
                query=getattr(case, "query", None),
                headers=getattr(case, "headers", None),
                body=getattr(case, "body", None),
                expected="response matches documented schema",
                actual_status=response.status_code,
                response_text=response.text,
                details=compact_exception_message(exc),
            )
        ) from None


def _draw_case_or_skip(*, operation, data, generation_mode, label: str):
    try:
        import schemathesis

        return data.draw(
            operation.as_strategy(generation_mode=generation_mode),
            label=label,
        )
    except (FailedHealthCheck, Unsatisfiable, InvalidArgument) as exc:
        pytest.skip(f"Schemathesis could not generate a usable case for {operation.label}: {exc}")
    except Exception as exc:
        message = str(exc).lower()
        generation_markers = ("could not generate", "failed health check", "filtered out", "unsatisfiable")
        if any(marker in message for marker in generation_markers):
            pytest.skip(f"Schemathesis generation issue for {operation.label}: {exc}")
        raise


@pytest.mark.parametrize(
    "operation",
    POSITIVE_OPERATIONS,
    ids=lambda operation: f"{operation.label} :: schemathesis positive simple coverage",
)
@settings(
    max_examples=POSITIVE_EXAMPLES,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow, HealthCheck.filter_too_much],
)
@given(data=st.data())
def test_contract_schemathesis_positive_simple_cases(operation, data, api_client):
    skip_if_collection_failed(LOAD_ERROR)

    from schemathesis import GenerationMode

    case = _draw_case_or_skip(
        operation=operation,
        data=data,
        generation_mode=GenerationMode.POSITIVE,
        label=f"{operation.label} positive input",
    )
    description = getattr(getattr(case.meta, "phase", None), "data", None)
    readable_description = getattr(description, "description", "Positive simple case")
    set_allure_test_metadata(
        title=f"{operation.label} | schemathesis positive | {readable_description}",
        runner="tests/contract/test_contract_schemathesis.py::test_contract_schemathesis_positive_simple_cases",
    )
    note(readable_description)
    note(f"path={case.path_parameters!r} query={case.query!r} headers={case.headers!r}")

    response = case.call(
        base_url=api_client.base_url.rstrip("/"),
        session=api_client.session,
        headers=_merge_headers(case, api_client),
    )
    if not 200 <= response.status_code < 400:
        raise AssertionError(
            build_schemathesis_failure_message(
                title=f"schemathesis positive simple coverage | {readable_description}",
                operation_label=operation.label,
                path_params=getattr(case, "path_parameters", None),
                query=getattr(case, "query", None),
                headers=getattr(case, "headers", None),
                body=getattr(case, "body", None),
                expected="2xx or 3xx response for valid input",
                actual_status=response.status_code,
                response_text=response.text,
            )
        )
    _validate_documented_response(operation, response, case)


@pytest.mark.negative
@pytest.mark.parametrize(
    "operation",
    NEGATIVE_OPERATIONS,
    ids=lambda operation: f"{operation.label} :: schemathesis negative simple coverage",
)
@settings(
    max_examples=NEGATIVE_EXAMPLES,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow, HealthCheck.filter_too_much],
)
@given(data=st.data())
def test_contract_schemathesis_negative_simple_cases(operation, data, api_client):
    skip_if_collection_failed(LOAD_ERROR)

    from schemathesis import GenerationMode

    case = _draw_case_or_skip(
        operation=operation,
        data=data,
        generation_mode=GenerationMode.NEGATIVE,
        label=f"{operation.label} negative input",
    )
    description = getattr(getattr(case.meta, "phase", None), "data", None)
    readable_description = getattr(description, "description", "Negative simple case")
    set_allure_test_metadata(
        title=f"{operation.label} | schemathesis negative | {readable_description}",
        runner="tests/contract/test_contract_schemathesis.py::test_contract_schemathesis_negative_simple_cases",
    )
    note(readable_description)
    note(f"path={case.path_parameters!r} query={case.query!r} headers={case.headers!r}")

    response = case.call(
        base_url=api_client.base_url.rstrip("/"),
        session=api_client.session,
        headers=_merge_headers(case, api_client),
    )
    if response.status_code < 400:
        raise AssertionError(
            build_schemathesis_failure_message(
                title=f"schemathesis negative simple coverage | {readable_description}",
                operation_label=operation.label,
                path_params=getattr(case, "path_parameters", None),
                query=getattr(case, "query", None),
                headers=getattr(case, "headers", None),
                body=getattr(case, "body", None),
                expected="4xx response for invalid input",
                actual_status=response.status_code,
                response_text=response.text,
            )
        )
    if response.status_code >= 500:
        raise AssertionError(
            build_schemathesis_failure_message(
                title=f"schemathesis negative simple coverage | {readable_description}",
                operation_label=operation.label,
                path_params=getattr(case, "path_parameters", None),
                query=getattr(case, "query", None),
                headers=getattr(case, "headers", None),
                body=getattr(case, "body", None),
                expected="client-side 4xx response for invalid input, not 5xx",
                actual_status=response.status_code,
                response_text=response.text,
            )
        )
    if _documented_for_validation(operation, response.status_code):
        _validate_documented_response(operation, response, case)
