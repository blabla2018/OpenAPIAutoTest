from __future__ import annotations

import os
from typing import Any

import pytest

from src.clients.api_client import ApiClient
from src.clients.auth_provider import AuthProvider
from src.config.runtime_settings import (
    DEFAULT_AUTH_HEADER_NAME,
    DEFAULT_AUTH_SCHEME,
    DEFAULT_BASE_URL,
    DEFAULT_SPEC_SOURCE,
)
from src.generators.openapi_loader import OpenApiLoader
from src.validators.response_validator import ResponseValidator


@pytest.fixture(scope="session")
def auth_provider() -> AuthProvider:
    return AuthProvider(
        header_name=os.getenv("AUTH_HEADER_NAME", DEFAULT_AUTH_HEADER_NAME),
        scheme=os.getenv("AUTH_SCHEME", DEFAULT_AUTH_SCHEME),
        default_token=os.getenv("API_TOKEN"),
    )


@pytest.fixture(scope="session")
def spec_source() -> str:
    return os.getenv("OPENAPI_SPEC_SOURCE", DEFAULT_SPEC_SOURCE)


@pytest.fixture(scope="session")
def base_url(spec_source: str) -> str:
    configured = os.getenv("API_BASE_URL")
    if configured:
        return configured
    loader = OpenApiLoader(spec_source)
    try:
        spec = loader.load()
    except Exception:
        return DEFAULT_BASE_URL
    return loader.default_base_url(spec, DEFAULT_BASE_URL)


@pytest.fixture
def api_client(base_url: str, auth_provider: AuthProvider) -> ApiClient:
    return ApiClient(base_url=base_url, default_headers=auth_provider.build_auth_headers())


@pytest.fixture
def unauthorized_client(base_url: str) -> ApiClient:
    return ApiClient(base_url=base_url)


@pytest.fixture
def invalid_token_client(base_url: str) -> ApiClient:
    header_name = os.getenv("AUTH_HEADER_NAME", DEFAULT_AUTH_HEADER_NAME)
    scheme = os.getenv("AUTH_SCHEME", DEFAULT_AUTH_SCHEME)
    token = os.getenv("INVALID_API_TOKEN", "invalid-token")
    value = f"{scheme} {token}" if scheme else token
    return ApiClient(base_url=base_url, default_headers={header_name: value})


@pytest.fixture
def empty_token_client(base_url: str) -> ApiClient:
    header_name = os.getenv("AUTH_HEADER_NAME", DEFAULT_AUTH_HEADER_NAME)
    scheme = os.getenv("AUTH_SCHEME", DEFAULT_AUTH_SCHEME)
    value = f"{scheme} " if scheme else ""
    return ApiClient(base_url=base_url, default_headers={header_name: value})


@pytest.fixture(scope="session")
def response_validator() -> ResponseValidator:
    return ResponseValidator()


@pytest.fixture
def unique_suffix() -> str:
    return "autotest-20260328"


def pytest_configure(config: Any) -> None:
    config.addinivalue_line("markers", "smoke: small stable smoke suite")
    config.addinivalue_line("markers", "contract: contract validation tests")
    config.addinivalue_line("markers", "negative: negative validation tests")
    config.addinivalue_line("markers", "workflow: workflow tests")
    config.addinivalue_line("markers", "generated: generated tests")
    config.addinivalue_line("markers", "auth: auth-related tests")
