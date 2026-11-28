def test_validation_error_returns_string_detail_and_errors_list(client):
    response = client.post(
        "/api/v1/users/",
        json={
            "email": "not-an-email",
            "full_name": "Test User",
            "password": "short",
        },
    )

    assert response.status_code == 422
    data = response.json()
    assert isinstance(data["detail"], str)
    assert data["detail"] == "Validation error"
    assert isinstance(data["errors"], list)
    assert len(data["errors"]) >= 1
