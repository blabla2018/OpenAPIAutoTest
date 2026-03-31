from __future__ import annotations

"""Поставщик токена для тестов.

Отдельный объект нужен затем, чтобы логика авторизации не была размазана
по фикстурам и тестам. Тесты спрашивают у него только готовые заголовки.
"""

import os
from dataclasses import dataclass


@dataclass
class AuthProvider:
    """Читает токен из окружения, кеширует его и умеет собрать auth header.

    В простом demo-режиме этого достаточно:
    - получить токен из `.env` / env vars;
    - не читать его заново на каждый тест;
    - сформировать нужный заголовок `Authorization: Bearer ...`
      или `x-api-key: ...`.
    """

    header_name: str = "Authorization"
    scheme: str = "Bearer"
    token_env_var: str = "API_TOKEN"
    refresh_token_env_var: str = "API_REFRESH_TOKEN"
    default_token: str | None = None

    _cached_token: str | None = None

    def get_token(self) -> str | None:
        """Возвращает текущий токен, сначала из кеша, затем из окружения."""

        if self._cached_token:
            return self._cached_token
        token = os.getenv(self.token_env_var) or self.default_token
        if token:
            self._cached_token = token
        return token

    def refresh(self) -> str | None:
        """Обновляет токен из refresh env var или из обычного токена.

        Для учебного проекта это не полноценный OAuth refresh flow,
        а просто пере-чтение значения из окружения.
        """

        refreshed = os.getenv(self.refresh_token_env_var) or os.getenv(self.token_env_var) or self.default_token
        self._cached_token = refreshed
        return refreshed

    def build_auth_headers(self) -> dict[str, str]:
        """Собирает итоговый auth header для клиента.

        Примеры результата:
        - `{"Authorization": "Bearer <token>"}`
        - `{"x-api-key": "<token>"}`
        """

        token = self.get_token()
        if not token:
            return {}
        if self.scheme:
            return {self.header_name: f"{self.scheme} {token}"}
        return {self.header_name: token}
