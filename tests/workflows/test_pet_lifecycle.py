from __future__ import annotations

import pytest

from tests.helpers import set_allure_test_metadata


@pytest.mark.workflow
def test_pet_lifecycle(api_client, unique_suffix):
    set_allure_test_metadata(
        title="pet lifecycle workflow",
        runner="tests/workflows/test_pet_lifecycle.py::test_pet_lifecycle",
    )
    if "reqres.in" in api_client.base_url:
        pytest.skip("Pet lifecycle workflow is specific to Swagger Petstore and is not applicable to ReqRes.")
    pet_id = 7000001
    create_payload = {
        "id": pet_id,
        "name": f"pet-{unique_suffix}",
        "photoUrls": ["https://example.com/photo.png"],
        "status": "available",
    }

    create_response = api_client.request("POST", "/pet", json=create_payload)
    assert create_response.status_code in {200, 201}, create_response.text

    get_response = api_client.request("GET", f"/pet/{pet_id}")
    assert get_response.status_code == 200, get_response.text
    assert get_response.json()["name"] == create_payload["name"]

    updated_payload = dict(create_payload)
    updated_payload["status"] = "sold"
    update_response = api_client.request("PUT", "/pet", json=updated_payload)
    assert update_response.status_code == 200, update_response.text

    get_after_update = api_client.request("GET", f"/pet/{pet_id}")
    assert get_after_update.status_code == 200, get_after_update.text
    assert get_after_update.json()["status"] == "sold"

    delete_response = api_client.request("DELETE", f"/pet/{pet_id}")
    assert delete_response.status_code in {200, 204}, delete_response.text
