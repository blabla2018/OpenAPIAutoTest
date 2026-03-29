from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class AuthProvider:
    header_name: str = "Authorization"
    scheme: str = "Bearer"
    token_env_var: str = "API_TOKEN"
    refresh_token_env_var: str = "API_REFRESH_TOKEN"
    default_token: str | None = None

    _cached_token: str | None = None

    def get_token(self) -> str | None:
        if self._cached_token:
            return self._cached_token
        token = os.getenv(self.token_env_var) or self.default_token
        if token:
            self._cached_token = token
        return token

    def refresh(self) -> str | None:
        refreshed = os.getenv(self.refresh_token_env_var) or os.getenv(self.token_env_var) or self.default_token
        self._cached_token = refreshed
        return refreshed

    def build_auth_headers(self) -> dict[str, str]:
        token = self.get_token()
        if not token:
            return {}
        if self.scheme:
            return {self.header_name: f"{self.scheme} {token}"}
        return {self.header_name: token}
