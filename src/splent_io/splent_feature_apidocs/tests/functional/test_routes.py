"""Functional tests for the API docs: the Swagger UI, the spec flasgger builds
from the views' docstrings and the product's settings, and the sidebar link
drawn in apikeys' slot (the menu registry's entry is in test_menus)."""

import pytest
from flask import render_template
from splent_framework.hooks.template_hooks import get_template_hooks

from splent_io.splent_feature_apidocs import TOKEN_SCHEME
from splent_io.splent_feature_apidocs.hooks import developer_link


@pytest.fixture
def settings(test_client, monkeypatch):
    """Set apidocs and apikeys settings for one test."""

    def _set(**values):
        for key, value in values.items():
            monkeypatch.setitem(test_client.application.config, key, value)

    _set(APIKEYS_HEADER_ALIASES=[])
    return _set


def _spec(test_client):
    return test_client.get("/apispec_1.json").get_json()


def test_swagger_ui_is_served(test_client):
    response = test_client.get("/apidocs/")

    assert response.status_code == 200
    assert "swagger" in response.data.decode().lower()


def test_swagger_ui_page_script_has_no_python_none(test_client):
    body = test_client.get("/apidocs/").data.decode()

    assert "let auth_config = None" not in body


def test_the_spec_is_titled_after_the_site(test_client, settings):
    settings(SITE_NAME="Reports", APIDOCS_TITLE="{SITE_NAME} REST API")

    assert _spec(test_client)["info"]["title"] == "Reports REST API"


def test_the_page_carries_the_same_title(test_client, settings):
    settings(SITE_NAME="Reports", APIDOCS_TITLE="{SITE_NAME} REST API")

    body = test_client.get("/apidocs/").data.decode()

    assert "<title>Reports REST API</title>" in body


def test_the_product_settings_describe_the_api(test_client, settings):
    settings(
        APIDOCS_TITLE="Reports API (v2)",
        APIDOCS_DESCRIPTION="Reports and their files.",
        APIDOCS_VERSION="2.0.0",
    )

    info = _spec(test_client)["info"]

    assert info == {
        "title": "Reports API (v2)",
        "description": "Reports and their files.",
        "version": "2.0.0",
    }


def test_a_change_of_settings_reaches_a_spec_already_built(test_client, settings):
    settings(APIDOCS_TITLE="First")
    assert _spec(test_client)["info"]["title"] == "First"

    settings(APIDOCS_TITLE="Second")
    assert _spec(test_client)["info"]["title"] == "Second"


def test_the_spec_says_a_token_goes_in_a_bearer_header(test_client, settings):
    spec = _spec(test_client)

    assert spec["securityDefinitions"][TOKEN_SCHEME]["name"] == "Authorization"
    assert spec["security"] == [{TOKEN_SCHEME: []}]


def test_the_spec_lists_the_header_aliases_apikeys_accepts(test_client, settings):
    settings(APIKEYS_HEADER_ALIASES=["X-API-Key"])

    spec = _spec(test_client)

    assert spec["securityDefinitions"]["X-API-Key"]["name"] == "X-API-Key"
    assert {"X-API-Key": []} in spec["security"]


def test_spec_documents_the_api_routes_when_they_are_installed(test_client):
    spec = _spec(test_client)
    rules = {rule.rule for rule in test_client.application.url_map.iter_rules()}

    if "/api/v1/datasets/upload" in rules:
        assert "/api/v1/datasets/upload" in spec["paths"]


# ── the sidebar link ─────────────────────────────────────────────────


def test_the_link_goes_in_the_developer_slot_of_apikeys():
    assert developer_link in get_template_hooks("apikeys.sidebar.developer")


def test_the_link_opens_the_docs(test_client):
    with test_client.application.test_request_context("/"):
        html = developer_link()

    assert 'href="/apidocs/"' in html
    assert "Read the API docs" in html


def test_the_tokens_template_draws_the_link(test_client):
    # Where it goes among the tokens entries is the template's call:
    # apikeys' own puts it after them, and a product's copy may put it
    # first, as uvlhub's does. The menu registry orders it by itself.
    if "apikeys.index" not in test_client.application.view_functions:
        pytest.skip("apikeys is not installed in this product")

    with test_client.application.test_request_context("/"):
        html = render_template("hooks/sidebar_tokens.html")

    assert "/developer/tokens" in html
    assert 'href="/apidocs/"' in html
