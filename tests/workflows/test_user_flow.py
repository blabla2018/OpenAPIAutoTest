from __future__ import annotations

import pytest

from tests.helpers import set_allure_test_metadata


@pytest.mark.workflow
def test_user_flow(unauthorized_client, unique_suffix):
    set_allure_test_metadata(
        title="user lifecycle workflow",
        runner="tests/workflows/test_user_flow.py::test_user_flow",
    )
    if "reqres.in" in unauthorized_client.base_url:
        pytest.skip("Current user workflow is Petstore-specific and is not applicable to ReqRes.")
    username = f"user-{unique_suffix}"
    create_payload = {
        "id": 880001,
        "username": username,
        "firstName": "Auto",
        "lastName": "Tester",
        "email": "autotest@example.com",
        "password": "secret",
        "phone": "12345",
        "userStatus": 1,
    }

    create_response = unauthorized_client.request("POST", "/user", json=create_payload)
    assert create_response.status_code in {200, 201}, create_response.text

    get_response = unauthorized_client.request("GET", f"/user/{username}")
    assert get_response.status_code == 200, get_response.text
    assert get_response.json()["username"] == username

    update_payload = dict(create_payload)
    update_payload["firstName"] = "Updated"
    update_response = unauthorized_client.request("PUT", f"/user/{username}", json=update_payload)
    assert update_response.status_code == 200, update_response.text

    get_after_update = unauthorized_client.request("GET", f"/user/{username}")
    assert get_after_update.status_code == 200, get_after_update.text
    assert get_after_update.json()["firstName"] == "Updated"

    delete_response = unauthorized_client.request("DELETE", f"/user/{username}")
    assert delete_response.status_code in {200, 204}, delete_response.text
