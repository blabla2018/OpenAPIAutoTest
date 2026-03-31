from __future__ import annotations

"""Генератор детерминированных негативных тест-кейсов."""

from collections.abc import Iterable
from copy import deepcopy
from typing import Any

from src.generators.case_generator import CaseGenerator
from src.generators.openapi_loader import OpenApiOperation
from src.models.test_case import ApiCase


class NegativeCaseGenerator(CaseGenerator):
    def generate(self, operations: Iterable[OpenApiOperation]) -> list[ApiCase]:
        """Строит негативные кейсы для всех переданных операций."""

        cases: list[ApiCase] = []
        for operation in operations:
            cases.extend(self._generate_negative_cases(operation))
        return cases

    def _generate_negative_cases(self, operation: OpenApiOperation) -> list[ApiCase]:
        """Собирает все негативные сценарии для одной операции."""

        cases: list[ApiCase] = []
        valid_params, full_params, path_values = self._build_params(operation.parameters)
        path = operation.path.format(**path_values)
        valid_body, full_body = self._build_bodies(operation)
        field_level_params = full_params or valid_params
        field_level_body = full_body if full_body is not None else valid_body

        # Каждый блок покрывает отдельный тип ошибок запроса.
        cases.extend(self._invalid_path_values(operation, path_values))
        cases.extend(self._missing_required_params(operation, path, valid_params, valid_body))
        cases.extend(self._invalid_param_values(operation, path, field_level_params, field_level_body))
        cases.extend(self._body_negative_cases(operation, path, field_level_params, field_level_body))

        return cases

    def _missing_required_params(
        self,
        operation: OpenApiOperation,
        path: str,
        valid_params: dict[str, Any],
        valid_body: Any,
    ) -> list[ApiCase]:
        """Генерирует кейсы, где required-параметры убираются по одному."""

        cases: list[ApiCase] = []
        for parameter in operation.parameters:
            if parameter.get("in") == "path":
                continue
            if not parameter.get("required"):
                continue
            mutated = dict(valid_params or {})
            mutated.pop(parameter["name"], None)
            cases.append(
                ApiCase(
                    name=f"negative | missing required parameter `{parameter['name']}`",
                    method=operation.method,
                    path=path,
                    operation_label=f"{operation.method} {operation.path}",
                    params=mutated or None,
                    json_body=valid_body,
                    requires_auth=operation.requires_auth,
                    expected_status=operation.error_status(400),
                    operation_id=operation.operation_id,
                    tags=operation.tags,
                )
            )
        return cases

    def _invalid_param_values(
        self,
        operation: OpenApiOperation,
        path: str,
        valid_params: dict[str, Any],
        valid_body: Any,
    ) -> list[ApiCase]:
        """Генерирует негативы для query/header/form параметров."""

        cases: list[ApiCase] = []
        for parameter in operation.parameters:
            if parameter.get("in") == "path":
                continue
            schema = parameter.get("schema", {})
            name = parameter["name"]
            if "enum" in schema:
                mutated = dict(valid_params or {})
                mutated[name] = "__invalid_enum__"
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` uses invalid enum value",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            invalid_value = self._invalid_type_value(schema)
            if invalid_value is not None:
                mutated = dict(valid_params or {})
                mutated[name] = invalid_value
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` has wrong type",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            if schema.get("format") in {"date", "date-time", "email", "uuid"}:
                mutated = dict(valid_params or {})
                mutated[name] = self._invalid_format_value(schema.get("format"))
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` has invalid format",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            elif self._looks_like_email_field(name):
                mutated = dict(valid_params or {})
                mutated[name] = "not-an-email"
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` violates heuristic email expectation from field name",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            range_breach = self._out_of_range_value(schema)
            if range_breach is not None:
                mutated = dict(valid_params or {})
                mutated[name] = range_breach
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` is outside allowed range",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            for label, invalid_value in self._field_requirement_negative_values(schema):
                mutated = dict(valid_params or {})
                mutated[name] = invalid_value
                cases.append(
                    ApiCase(
                        name=f"negative | parameter `{name}` violates field rule `{label}`",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=valid_body,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
        return cases

    def _body_negative_cases(
        self,
        operation: OpenApiOperation,
        path: str,
        valid_params: dict[str, Any],
        valid_body: Any,
    ) -> list[ApiCase]:
        """Генерирует негативы для request body."""

        if valid_body is None:
            return []
        # Общие сценарии для любого body: body отсутствует или content-type неверный.
        cases: list[ApiCase] = [
            ApiCase(
                name="negative | request body is missing",
                method=operation.method,
                path=path,
                operation_label=f"{operation.method} {operation.path}",
                params=valid_params or None,
                json_body=None,
                requires_auth=operation.requires_auth,
                expected_status=operation.error_status(400),
                operation_id=operation.operation_id,
                tags=operation.tags,
            ),
            ApiCase(
                name="negative | content type is invalid",
                method=operation.method,
                path=path,
                operation_label=f"{operation.method} {operation.path}",
                params=valid_params or None,
                headers={"Content-Type": "text/plain"},
                json_body="not-json",
                requires_auth=operation.requires_auth,
                expected_status=operation.error_status(415),
                operation_id=operation.operation_id,
                tags=operation.tags,
                content_type="text/plain",
            ),
        ]

        if isinstance(valid_body, dict):
            # Отдельно проверяем пропуски required-полей.
            required_fields = operation.request_body.get("content", {}).get("application/json", {}).get("schema", {}).get("required", [])
            for field_name in required_fields:
                mutated = deepcopy(valid_body)
                mutated.pop(field_name, None)
                cases.append(
                    ApiCase(
                        name=f"negative | body misses required field `{field_name}`",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=valid_params or None,
                        json_body=mutated,
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
            schema = operation.request_body.get("content", {}).get("application/json", {}).get("schema", {})
            for field_path, field_schema in self._iter_object_fields(schema):
                field_label = ".".join(field_path)
                # Далее точечно ломаем конкретные поля вложенного объекта.
                wrong_type = self._invalid_body_type_value(field_schema)
                if wrong_type is not None:
                    mutated = deepcopy(valid_body)
                    if self._set_nested_value(mutated, field_path, wrong_type):
                        cases.append(
                            ApiCase(
                                name=f"negative | body field `{field_label}` has wrong type",
                                method=operation.method,
                                path=path,
                                operation_label=f"{operation.method} {operation.path}",
                                params=valid_params or None,
                                json_body=mutated,
                                requires_auth=operation.requires_auth,
                                expected_status=operation.error_status(400),
                                operation_id=operation.operation_id,
                                tags=operation.tags,
                            )
                        )
                for label, invalid_value in self._field_requirement_negative_values(field_schema):
                    mutated = deepcopy(valid_body)
                    if self._set_nested_value(mutated, field_path, invalid_value):
                        cases.append(
                            ApiCase(
                                name=f"negative | body field `{field_label}` violates field rule `{label}`",
                                method=operation.method,
                                path=path,
                                operation_label=f"{operation.method} {operation.path}",
                                params=valid_params or None,
                                json_body=mutated,
                                requires_auth=operation.requires_auth,
                                expected_status=operation.error_status(400),
                                operation_id=operation.operation_id,
                                tags=operation.tags,
                            )
                        )
                invalid_format = self._invalid_format_value(field_schema.get("format"))
                if invalid_format is not None:
                    mutated = deepcopy(valid_body)
                    if self._set_nested_value(mutated, field_path, invalid_format):
                        cases.append(
                            ApiCase(
                                name=f"negative | body field `{field_label}` has invalid format",
                                method=operation.method,
                                path=path,
                                operation_label=f"{operation.method} {operation.path}",
                                params=valid_params or None,
                                json_body=mutated,
                                requires_auth=operation.requires_auth,
                                expected_status=operation.error_status(400),
                                operation_id=operation.operation_id,
                                tags=operation.tags,
                            )
                        )
                elif self._looks_like_email_field(field_label):
                    mutated = deepcopy(valid_body)
                    if self._set_nested_value(mutated, field_path, "not-an-email"):
                        cases.append(
                            ApiCase(
                                name=f"negative | body field `{field_label}` violates heuristic email expectation from field name",
                                method=operation.method,
                                path=path,
                                operation_label=f"{operation.method} {operation.path}",
                                params=valid_params or None,
                                json_body=mutated,
                                requires_auth=operation.requires_auth,
                                expected_status=operation.error_status(400),
                                operation_id=operation.operation_id,
                                tags=operation.tags,
                            )
                        )
        return cases

    def _invalid_path_values(self, operation: OpenApiOperation, valid_path_values: dict[str, Any]) -> list[ApiCase]:
        """Генерирует негативы для path-параметров."""

        cases: list[ApiCase] = []
        for parameter in operation.parameters:
            if parameter.get("in") != "path":
                continue

            schema = parameter.get("schema", {})
            name = parameter["name"]
            wrong_type = self._invalid_type_value(schema)
            if wrong_type is not None:
                mutated_values = dict(valid_path_values)
                mutated_values[name] = wrong_type
                cases.append(
                    ApiCase(
                        name=f"negative | path parameter `{name}` has wrong type",
                        method=operation.method,
                        path=operation.path.format(**mutated_values),
                        operation_label=f"{operation.method} {operation.path}",
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )

            if schema.get("type") in {"integer", "number"}:
                mutated_values = dict(valid_path_values)
                mutated_values[name] = 999999999999999999999999999
                cases.append(
                    ApiCase(
                        name=f"negative | path parameter `{name}` is an extreme large numeric value",
                        method=operation.method,
                        path=operation.path.format(**mutated_values),
                        operation_label=f"{operation.method} {operation.path}",
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
                mutated_values = dict(valid_path_values)
                mutated_values[name] = -1
                cases.append(
                    ApiCase(
                        name=f"negative | path parameter `{name}` is a negative numeric value",
                        method=operation.method,
                        path=operation.path.format(**mutated_values),
                        operation_label=f"{operation.method} {operation.path}",
                        requires_auth=operation.requires_auth,
                        expected_status=operation.error_status(400),
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )

                if "404" in operation.definition.get("responses", {}):
                    mutated_values = dict(valid_path_values)
                    mutated_values[name] = 987654321
                    cases.append(
                        ApiCase(
                            name=f"negative | path parameter `{name}` points to a non-existing resource",
                            method=operation.method,
                            path=operation.path.format(**mutated_values),
                            operation_label=f"{operation.method} {operation.path}",
                            requires_auth=operation.requires_auth,
                            expected_status=404,
                            operation_id=operation.operation_id,
                            tags=operation.tags,
                        )
                    )

            if f"/{{{name}}}" in operation.path:
                cases.append(
                    ApiCase(
                        name=f"negative | required path parameter `{name}` is omitted from URL",
                        method=operation.method,
                        path=operation.path.replace(f"/{{{name}}}", "/"),
                        operation_label=f"{operation.method} {operation.path}",
                        requires_auth=operation.requires_auth,
                        expected_status=404,
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                    )
                )
        return cases

    @staticmethod
    def _invalid_type_value(schema: dict[str, Any]) -> Any | None:
        """Подбирает неправильный тип для параметров вне body."""

        schema_type = schema.get("type")
        if schema_type in {"integer", "number"}:
            return "not-a-number"
        if schema_type == "boolean":
            return "not-a-boolean"
        if schema_type == "array":
            return "not-an-array"
        if schema_type == "object":
            return "not-an-object"
        if schema_type == "string":
            return 999
        return None

    @staticmethod
    def _invalid_body_type_value(schema: dict[str, Any]) -> Any | None:
        """Подбирает неправильный тип именно для body-полей.

        Значения здесь стараемся делать простыми и наглядными для отчета.
        """

        schema_type = schema.get("type")
        if schema_type in {"integer", "number"}:
            return "not-a-number"
        if schema_type == "boolean":
            return "not-a-boolean"
        if schema_type == "array":
            return {"wrong": "type"}
        if schema_type == "object":
            return "not-an-object"
        if schema_type == "string":
            return 1
        return None

    @staticmethod
    def _out_of_range_value(schema: dict[str, Any]) -> Any | None:
        """Создает значение за пределами описанного диапазона."""

        if "minimum" in schema:
            return schema["minimum"] - 1
        if "maximum" in schema:
            return schema["maximum"] + 1
        if "minLength" in schema:
            return ""
        if "maxLength" in schema:
            return "x" * (schema["maxLength"] + 1)
        return None

    @staticmethod
    def _field_requirement_negative_values(schema: dict[str, Any]) -> list[tuple[str, Any]]:
        """Возвращает значения, нарушающие известные ограничения поля."""

        values: list[tuple[str, Any]] = []
        schema_type = schema.get("type")
        if schema_type == "string":
            if "maxLength" in schema:
                values.append((f"maxLength>{schema['maxLength']}", "x" * (schema["maxLength"] + 1)))
            if "minLength" in schema and schema["minLength"] > 0:
                values.append((f"shorter than minLength={schema['minLength']}", "x" * (schema["minLength"] - 1)))
        if schema_type == "integer":
            values.append(("negative integer", -1))
            values.append(("extreme large integer", 999999999999999999999999999))
            if "minimum" in schema:
                values.append((f"below minimum={schema['minimum']}", int(schema["minimum"]) - 1))
            if "maximum" in schema:
                values.append((f"above maximum={schema['maximum']}", int(schema["maximum"]) + 1))
        if schema_type == "number":
            values.append(("negative number", -1.0))
            values.append(("extreme large number", 1e308))
            if "minimum" in schema:
                values.append((f"below minimum={schema['minimum']}", float(schema["minimum"]) - 1.0))
            if "maximum" in schema:
                values.append((f"above maximum={schema['maximum']}", float(schema["maximum"]) + 1.0))
        if schema_type == "boolean":
            values.append(("expected boolean but got text", "not-a-boolean"))
            values.append(("expected boolean but got integer", 1))
        return values

    @staticmethod
    def _infer_type(value: Any) -> str:
        """Определяет тип python-значения в терминах JSON Schema."""

        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, float):
            return "number"
        if isinstance(value, list):
            return "array"
        if isinstance(value, dict):
            return "object"
        return "string"

    @staticmethod
    def _invalid_format_value(schema_format: str | None) -> Any | None:
        """Готовые невалидные значения для поддержанных string format."""

        if schema_format == "email":
            return "not-an-email"
        if schema_format == "uuid":
            return "not-a-uuid"
        if schema_format == "date":
            return "2026-99-99"
        if schema_format == "date-time":
            return "not-a-datetime"
        return None
