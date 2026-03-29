from __future__ import annotations

from typing import Any
from urllib.parse import urljoin

import requests


class ApiClient:
    def __init__(
        self,
        base_url: str,
        default_headers: dict[str, str] | None = None,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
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
        merged_headers = dict(self.default_headers)
        if headers:
            merged_headers.update(headers)
        if content_type and "Content-Type" not in merged_headers:
            merged_headers["Content-Type"] = content_type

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
