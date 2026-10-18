"""Functional tests for the API docs: the Swagger UI, the spec flasgger builds
from the views' docstrings, and the sidebar link."""


def test_swagger_ui_is_served(test_client):
    response = test_client.get("/apidocs/")

    assert response.status_code == 200
    assert "swagger" in response.data.decode().lower()


def test_spec_carries_uvlhubs_template(test_client):
    spec = test_client.get("/apispec_1.json").get_json()

    assert spec["info"]["title"] == "UVLHub Rest API (v1)"
    assert spec["securityDefinitions"]["ApiKeyAuth"]["name"] == "X-API-Key"


def test_spec_documents_the_api_routes_when_they_are_installed(test_client):
    spec = test_client.get("/apispec_1.json").get_json()
    rules = {rule.rule for rule in test_client.application.url_map.iter_rules()}

    if "/api/v1/datasets/upload" in rules:
        assert "/api/v1/datasets/upload" in spec["paths"]


def test_swagger_ui_page_script_has_no_python_none(test_client):
    body = test_client.get("/apidocs/").data.decode()

    assert "let auth_config = None" not in body
