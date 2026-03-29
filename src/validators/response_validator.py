from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator
from requests import Response


class ResponseValidator:
    def assert_http_response(
        self,
        *,
        response: Response,
        response_schema: dict[str, Any] | None,
        required_fields: list[str] | None = None,
    ) -> None:
        if response_schema is None:
            return
        payload: Any
        try:
            payload = response.json()
        except ValueError:
            payload = response.text
        self.assert_response(
            response_data=payload,
            response_schema=response_schema,
            required_fields=required_fields,
        )

    def assert_response(
        self,
        *,
        response_data: Any | None,
        response_schema: dict[str, Any] | None,
        required_fields: list[str] | None = None,
    ) -> None:
        if response_schema is None or response_data is None:
            return
        Draft202012Validator(response_schema).validate(response_data)
        if required_fields and isinstance(response_data, dict):
            missing = [field for field in required_fields if field not in response_data]
            assert not missing, f"Response is missing required fields: {missing}"
