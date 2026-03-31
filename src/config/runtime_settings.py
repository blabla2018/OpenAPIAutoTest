from __future__ import annotations

"""Безопасные runtime-настройки проекта.

Сюда выносятся несекретные defaults, а реальные секреты читаются из `.env`
или из системных переменных окружения.
"""

import os
from pathlib import Path


# Значения по умолчанию, которые можно смело хранить в git.
DEFAULT_SPEC_SOURCE = "specs/reqres-openapi.json"
DEFAULT_BASE_URL = "https://reqres.in"
DEFAULT_AUTH_HEADER_NAME = "x-api-key"
DEFAULT_AUTH_SCHEME = ""


def load_dotenv(path: str = ".env") -> None:
    """Подгружает локальный `.env`, если он существует.

    Мы делаем простой встроенный парсер, чтобы не тащить отдельную
    зависимость ради нескольких переменных окружения.
    """

    env_path = Path(path)
    if not env_path.exists():
        return

    # Читаем файл построчно и подмешиваем только те переменные,
    # которых еще нет в окружении процесса.
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


# Загружаем `.env` сразу при импорте модуля, чтобы фикстуры и генераторы
# видели одно и то же окружение.
load_dotenv()
