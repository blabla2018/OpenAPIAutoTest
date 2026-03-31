from __future__ import annotations

"""Описание универсального тест-кейса, который исполняют pytest-тесты.

Этот модуль особенно важен для новичка, потому что именно здесь видно:
- что именно считается "одним тест-кейсом" в нашем фреймворке;
- какие данные генератор обязан подготовить до запуска теста;
- какие ожидания мы храним рядом с запросом.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ApiCase:
    """Единица автогенерации тестов для одного HTTP-запроса.

    Один объект `ApiCase` описывает не код теста, а данные для прогона:
    - какой HTTP-метод использовать;
    - по какому пути идти;
    - какие параметры и body отправить;
    - нужна ли авторизация;
    - какой статус-код мы ожидаем;
    - нужно ли дополнительно валидировать JSON-ответ по схеме.

    Генераторы создают много таких объектов, а pytest затем параметризует
    одну тестовую функцию списком `ApiCase`. Благодаря этому мы не пишем
    руками отдельный файл и отдельную функцию под каждый endpoint.
    """

    # Человекочитаемое имя кейса, которое видно в collect-only и отчетах.
    name: str
    # HTTP-метод запроса: GET, POST, PUT и т.д.
    method: str
    # Уже материализованный путь запроса, например /api/users/2.
    path: str
    # Удобная подпись исходной OpenAPI-операции, например "GET /api/users".
    operation_label: str | None = None
    # Query-параметры или form/query-параметры, если они нужны конкретному кейсу.
    params: dict[str, Any] | None = None
    # Дополнительные заголовки именно для этого кейса.
    headers: dict[str, str] | None = None
    # Тело запроса в JSON-представлении или простое значение для text/plain кейсов.
    json_body: Any | None = None
    # Нужен ли для операции авторизованный клиент.
    requires_auth: bool = False
    # Ожидаемый HTTP-статус для этого сценария.
    expected_status: int = 200
    # Идентификатор операции из OpenAPI, если он есть.
    operation_id: str | None = None
    # Теги из OpenAPI. Их удобно использовать для фильтрации и группировки.
    tags: list[str] = field(default_factory=list)
    # Content-Type, который нужно отправить вместе с запросом.
    content_type: str | None = "application/json"
    # Список обязательных полей успешного ответа, если мы валидируем response.
    expected_required_fields: list[str] = field(default_factory=list)
    # JSON Schema ответа, если хотим дополнительно проверить контракт.
    response_schema: dict[str, Any] | None = None

    @property
    def id(self) -> str:
        """Возвращает стабильный идентификатор кейса для pytest и отчетов."""

        operation = self.operation_label or self.operation_id or f"{self.method} {self.path}"
        return f"{operation} :: {self.name}"
