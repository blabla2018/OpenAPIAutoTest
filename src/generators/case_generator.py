from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from typing import Any

from src.generators.openapi_loader import OpenApiOperation
from src.models.test_case import ApiCase


class CaseGenerator:
    def generate(self, operations: Iterable[OpenApiOperation]) -> list[ApiCase]:
        cases: list[ApiCase] = []
        for operation in operations:
            if not self._is_reliable_standalone_positive(operation):
                continue
            cases.extend(self._generate_operation_cases(operation))
        return cases

    def _generate_operation_cases(self, operation: OpenApiOperation) -> list[ApiCase]:
        minimal_params, full_params, path_values = self._build_params(operation.parameters)
        path = operation.path.format(**path_values)
        json_body_min, json_body_full = self._build_bodies(operation)
        response_required_fields = operation.response_schema.get("required", []) if operation.response_schema else []
        expected_status = operation.success_response[0] if operation.success_response else 200

        cases = [
            ApiCase(
                name="positive | valid request with only required inputs",
                method=operation.method,
                path=path,
                operation_label=f"{operation.method} {operation.path}",
                params=minimal_params or None,
                json_body=json_body_min,
                requires_auth=operation.requires_auth,
                expected_status=expected_status,
                operation_id=operation.operation_id,
                tags=operation.tags,
                expected_required_fields=list(response_required_fields),
                response_schema=operation.response_schema,
            ),
            ApiCase(
                name="positive | valid request with all supported inputs",
                method=operation.method,
                path=path,
                operation_label=f"{operation.method} {operation.path}",
                params=full_params or None,
                json_body=json_body_full,
                requires_auth=operation.requires_auth,
                expected_status=expected_status,
                operation_id=operation.operation_id,
                tags=operation.tags,
                expected_required_fields=list(response_required_fields),
                response_schema=operation.response_schema,
            ),
        ]
        cases.extend(
            self._parameter_boundary_cases(
                operation=operation,
                path=path,
                params=full_params,
                json_body=json_body_full,
                expected_status=expected_status,
                required_fields=response_required_fields,
            )
        )
        cases.extend(
            self._body_boundary_cases(
                operation=operation,
                path=path,
                params=full_params,
                json_body=json_body_full,
                expected_status=expected_status,
                required_fields=response_required_fields,
            )
        )
        return cases

    def _build_params(
        self,
        parameters: list[dict[str, Any]],
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        minimal_query: dict[str, Any] = {}
        full_query: dict[str, Any] = {}
        path_values: dict[str, Any] = {}

        for parameter in parameters:
            schema = parameter.get("schema", {})
            location = parameter.get("in")
            name = parameter["name"]
            sample = self._sample_value(schema, include_optional=False, field_name=name)
            rich_sample = self._sample_value(schema, include_optional=True, field_name=name)
            if location == "path":
                path_values[name] = sample
                continue
            if parameter.get("required"):
                minimal_query[name] = sample
            if rich_sample is not None:
                full_query[name] = rich_sample
            elif sample is not None:
                full_query[name] = sample
        return minimal_query, full_query, path_values

    def _build_bodies(
        self,
        operation: OpenApiOperation,
    ) -> tuple[Any | None, Any | None]:
        request_body = operation.request_body
        if not request_body:
            return None, None

        content = request_body.get("content", {})
        media_type = content.get("application/json") or next(iter(content.values()), None)
        if not media_type:
            return None, None

        schema = media_type.get("schema")
        if not schema:
            return None, None
        minimal = self._sample_value(schema, include_optional=False)
        full = self._sample_value(schema, include_optional=True)
        return minimal, full

    def _sample_value(
        self,
        schema: dict[str, Any],
        *,
        include_optional: bool,
        field_name: str | None = None,
    ) -> Any:
        schema = deepcopy(schema)
        if "enum" in schema:
            return schema["enum"][0]
        if "default" in schema:
            return schema["default"]
        if "example" in schema:
            return schema["example"]

        schema_type = schema.get("type")
        schema_format = schema.get("format")

        if schema_type == "object" or "properties" in schema:
            properties = schema.get("properties", {})
            required = set(schema.get("required", []))
            payload: dict[str, Any] = {}
            for name, property_schema in properties.items():
                if name in required or include_optional:
                    payload[name] = self._sample_value(property_schema, include_optional=include_optional, field_name=name)
            return payload

        if schema_type == "array":
            item_schema = schema.get("items", {})
            min_items = schema.get("minItems", 1) or 1
            items = [self._sample_value(item_schema, include_optional=include_optional, field_name=field_name)]
            if include_optional and min_items > 1:
                while len(items) < min_items:
                    items.append(self._sample_value(item_schema, include_optional=include_optional, field_name=field_name))
            return items

        if schema_type == "integer":
            if "minimum" in schema:
                return schema["minimum"]
            return 1

        if schema_type == "number":
            if "minimum" in schema:
                return float(schema["minimum"])
            return 1.5

        if schema_type == "boolean":
            return True

        if schema_type == "string":
            if self._looks_like_email_field(field_name):
                return "valid.user@example.com"
            if schema_format == "date-time":
                return "2026-01-01T00:00:00Z"
            if schema_format == "date":
                return "2026-01-01"
            if schema_format == "email":
                return "user@example.com"
            if schema_format == "uuid":
                return "123e4567-e89b-12d3-a456-426614174000"
            if schema_format == "binary":
                return "binary-placeholder"
            return "sample-string"

        return None

    def _parameter_boundary_cases(
        self,
        *,
        operation: OpenApiOperation,
        path: str,
        params: dict[str, Any],
        json_body: Any,
        expected_status: int,
        required_fields: list[str],
    ) -> list[ApiCase]:
        cases: list[ApiCase] = []
        base_params = dict(params or {})
        for parameter in operation.parameters:
            if parameter.get("in") == "path":
                continue
            name = parameter["name"]
            for label, value in self._valid_boundary_values(parameter.get("schema", {}), field_name=name):
                mutated = dict(base_params)
                mutated[name] = value
                cases.append(
                    ApiCase(
                        name=f"positive | parameter `{name}` honors boundary `{label}`",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=mutated,
                        json_body=json_body,
                        requires_auth=operation.requires_auth,
                        expected_status=expected_status,
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                        expected_required_fields=list(required_fields),
                        response_schema=operation.response_schema,
                    )
                )
        return cases

    def _body_boundary_cases(
        self,
        *,
        operation: OpenApiOperation,
        path: str,
        params: dict[str, Any],
        json_body: Any,
        expected_status: int,
        required_fields: list[str],
    ) -> list[ApiCase]:
        if not isinstance(json_body, dict):
            return []
        request_body = operation.request_body or {}
        schema = request_body.get("content", {}).get("application/json", {}).get("schema", {})
        if not schema:
            return []

        cases: list[ApiCase] = []
        for field_path, field_schema in self._iter_object_fields(schema):
            field_label = ".".join(field_path)
            for label, value in self._valid_boundary_values(field_schema, field_name=field_label):
                mutated = deepcopy(json_body)
                if not self._set_nested_value(mutated, field_path, value):
                    continue
                cases.append(
                    ApiCase(
                        name=f"positive | body field `{field_label}` honors boundary `{label}`",
                        method=operation.method,
                        path=path,
                        operation_label=f"{operation.method} {operation.path}",
                        params=params or None,
                        json_body=mutated,
                        requires_auth=operation.requires_auth,
                        expected_status=expected_status,
                        operation_id=operation.operation_id,
                        tags=operation.tags,
                        expected_required_fields=list(required_fields),
                        response_schema=operation.response_schema,
                    )
                )
        return cases

    def _iter_object_fields(
        self,
        schema: dict[str, Any],
        prefix: tuple[str, ...] = (),
    ) -> list[tuple[tuple[str, ...], dict[str, Any]]]:
        fields: list[tuple[tuple[str, ...], dict[str, Any]]] = []
        if not isinstance(schema, dict):
            return fields
        properties = schema.get("properties", {})
        for name, property_schema in properties.items():
            path = prefix + (name,)
            fields.append((path, property_schema))
            property_type = property_schema.get("type")
            if property_type == "object" or "properties" in property_schema:
                fields.extend(self._iter_object_fields(property_schema, path))
        return fields

    def _set_nested_value(self, payload: dict[str, Any], field_path: tuple[str, ...], value: Any) -> bool:
        current: Any = payload
        for segment in field_path[:-1]:
            if not isinstance(current, dict) or segment not in current:
                return False
            current = current[segment]
        if not isinstance(current, dict) or field_path[-1] not in current:
            return False
        current[field_path[-1]] = value
        return True

    def _valid_boundary_values(self, schema: dict[str, Any], *, field_name: str | None = None) -> list[tuple[str, Any]]:
        values: list[tuple[str, Any]] = []
        schema_type = schema.get("type")
        schema_format = schema.get("format")
        if schema_type == "string":
            min_length = schema.get("minLength")
            max_length = schema.get("maxLength")
            valid_format = self._valid_format_value(schema_format)
            if valid_format is not None:
                values.append((f"valid format `{schema_format}`", valid_format))
            elif self._looks_like_email_field(field_name):
                values.append(("heuristic email-like value from field name", "valid.user@example.com"))
            if isinstance(min_length, int):
                values.append((f"minLength={min_length}", "x" * min_length))
            if isinstance(max_length, int) and max_length != min_length:
                values.append((f"maxLength={max_length}", "x" * max_length))
        if schema_type == "boolean":
            values.append(("boolean=true", True))
            values.append(("boolean=false", False))
        if schema_type == "integer":
            minimum = schema.get("minimum")
            maximum = schema.get("maximum")
            if minimum is not None:
                values.append((f"minimum={minimum}", int(minimum)))
            if maximum is not None and maximum != minimum:
                values.append((f"maximum={maximum}", int(maximum)))
        if schema_type == "number":
            minimum = schema.get("minimum")
            maximum = schema.get("maximum")
            if minimum is not None:
                values.append((f"minimum={minimum}", float(minimum)))
            if maximum is not None and maximum != minimum:
                values.append((f"maximum={maximum}", float(maximum)))
        return values

    def _is_reliable_standalone_positive(self, operation: OpenApiOperation) -> bool:
        has_path_parameters = any(parameter.get("in") == "path" for parameter in operation.parameters)
        if has_path_parameters:
            return False
        if operation.method in {"PUT", "PATCH", "DELETE"}:
            return False
        if operation.method == "POST" and "update" in operation.operation_id.lower():
            return False
        return True

    @staticmethod
    def _valid_format_value(schema_format: str | None) -> Any | None:
        if schema_format == "email":
            return "valid.user@example.com"
        if schema_format == "uuid":
            return "123e4567-e89b-12d3-a456-426614174000"
        if schema_format == "date":
            return "2026-03-28"
        if schema_format == "date-time":
            return "2026-03-28T12:34:56Z"
        return None

    @staticmethod
    def _looks_like_email_field(field_name: str | None) -> bool:
        if not field_name:
            return False
        normalized = field_name.lower().replace("-", "").replace("_", "").replace(".", "")
        return normalized.endswith("email") or normalized == "email"
