from __future__ import annotations

"""Небольшие фабрики тестовых данных для ручных workflow-тестов.

Идея этого слоя:
- generated-тесты не должны зависеть от существующих данных;
- если сценарию нужны реальные данные, их должен создать workflow через factory;
- фабрика делает тестовые payload-ы уникальными и предсказуемыми.
"""

from datetime import datetime, timezone


def unique_suffix(prefix: str = "autotest") -> str:
    """Возвращает короткий уникальный suffix для тестовых сущностей."""

    timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{prefix}-{timestamp}"


def unique_email(prefix: str = "autotest") -> str:
    """Создает уникальный email для тестовых пользователей."""

    return f"{unique_suffix(prefix)}@example.com"


def reqres_legacy_user_payload(name: str = "autotest-user", job: str = "qa") -> dict[str, str]:
    """Возвращает простой payload для legacy create/update сценариев ReqRes."""

    return {
        "name": name,
        "job": job,
    }
