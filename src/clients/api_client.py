from __future__ import annotations

"""Небольшая обертка над requests для отправки API-запросов из тестов."""

from typing import Any
from urllib.parse import urljoin

import requests


class ApiClient:
    """Клиент, который знает базовый URL и общие заголовки для тестов.

    Идея простая: сами тесты не должны каждый раз собирать полный URL,
    вручную подмешивать auth header и дублировать timeout.
    """

    def __init__(
        self,
        base_url: str,
        default_headers: dict[str, str] | None = None,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        """Сохраняет общие настройки, которые будут использоваться каждым запросом."""

        self.base_url = base_url.rstrip("/") + "/"
        self.default_headers = default_headers or {}
        self.timeout = timeout
        self.session = session or requests.Session()

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        json: Any | None = None,
        data: Any | None = None,
        content_type: str | None = None,
    ) -> requests.Response:
        """Отправляет HTTP-запрос с учетом общих и локальных заголовков.

        Что здесь происходит:
        - берем дефолтные заголовки клиента;
        - поверх них накладываем заголовки конкретного теста;
        - если тест просит Content-Type, а заголовок еще не задан, добавляем его;
        - собираем полный URL и делегируем реальный вызов библиотеке requests.
        """

        # Сначала копируем общие заголовки клиента, чтобы не мутировать исходный dict.
        merged_headers = dict(self.default_headers)
        # Затем поверх них накладываем headers конкретного кейса.
        if headers:
            merged_headers.update(headers)
        # Content-Type подмешиваем отдельно, чтобы тест мог передать его как явный параметр.
        if content_type and "Content-Type" not in merged_headers:
            merged_headers["Content-Type"] = content_type

        # urljoin аккуратно склеивает base_url и относительный путь endpoint-а.
        url = urljoin(self.base_url, path.lstrip("/"))
        return self.session.request(
            method=method.upper(),
            url=url,
            params=params,
            headers=merged_headers,
            json=json,
            data=data,
            timeout=self.timeout,
        )
