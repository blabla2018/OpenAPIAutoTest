from __future__ import annotations

"""Валидация HTTP-ответов по JSON Schema и списку required-полей."""

from typing import Any

from jsonschema import Draft202012Validator
from requests import Response


class ResponseValidator:
    """Проверяет, что ответ API соответствует контракту из OpenAPI."""

    def assert_http_response(
        self,
        *,
        response: Response,
        response_schema: dict[str, Any] | None,
        required_fields: list[str] | None = None,
    ) -> None:
        """Извлекает payload из requests.Response и валидирует его дальше.

        Если тело не JSON, мы не падаем сразу с ошибкой декодирования,
        а передаем текст дальше. Это полезно для диагностики "кривых"
        ответов публичных demo API.
        """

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
        """Проверяет сам объект ответа на соответствие схеме.

        Здесь две проверки:
        - полная валидация по JSON Schema;
        - дополнительная проверка required-полей в dict-ответе.
        """

        if response_schema is None or response_data is None:
            return
        # Полная контрактная проверка по схеме OpenAPI/JSON Schema.
        Draft202012Validator(response_schema).validate(response_data)
        # Явная проверка required-полей делает сообщение об ошибке понятнее новичку.
        if required_fields and isinstance(response_data, dict):
            missing = [field for field in required_fields if field not in response_data]
            assert not missing, f"Response is missing required fields: {missing}"
