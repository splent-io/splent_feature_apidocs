"""Functional tests for the API docs: the Swagger UI, the OpenAPI document
generated from the product's routes and settings, and the sidebar link
drawn in apikeys' slot (the menu registry's entry is in test_menus)."""

import logging

import pytest
from flask import render_template
from splent_framework.hooks.template_hooks import get_template_hooks

from splent_io.splent_feature_apidocs import BEARER_SCHEME, SWAGGER_UI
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
    response = test_client.get("/apispec_1.json")
    assert response.status_code == 200
    return response.get_json()


@pytest.fixture
def fresh_spec(test_client):
    """The document built again from the views as they are now."""
    test_client.application.extensions.pop("splent_apidocs", None)
    yield
    test_client.application.extensions.pop("splent_apidocs", None)


def test_swagger_ui_is_served(test_client):
    response = test_client.get("/apidocs/")

    assert response.status_code == 200
    assert "swagger" in response.data.decode().lower()


def test_swagger_ui_page_script_has_no_python_none(test_client):
    body = test_client.get("/apidocs/").data.decode()

    assert "let auth_config = None" not in body


def test_the_page_loads_the_swagger_ui_apidocs_ships(test_client):
    """flasgger's own is Swagger UI 3.15.1, which reads no OpenAPI 3.1."""
    body = test_client.get("/apidocs/").data.decode()

    for filename in SWAGGER_UI.values():
        url = f"/apidocs/dist/{filename}"
        assert url in body
        assert test_client.get(url).status_code == 200


def test_the_page_reads_the_spec_at_its_old_address(test_client):
    body = test_client.get("/apidocs/").data.decode()

    assert '"url": "/apispec_1.json"' in body


def test_the_page_offers_the_document_of_each_version(test_client):
    from splent_io.splent_feature_apidocs.openapi import api_versions

    body = test_client.get("/apidocs/").data.decode()

    for version in api_versions(test_client.application)[1:]:
        assert f'"url": "/api/{version}/openapi.json"' in body


def test_the_page_keeps_to_the_content_security_policy(test_client):
    """Its own script and style, from the product's address: no inline
    script or style for the policy to refuse, and no font or script of
    another site (flasgger's page fetched Google's fonts)."""
    import re

    body = test_client.get("/apidocs/").data.decode()

    assert "<style" not in body
    assert not re.search(r"<script(?![^>]*\bsrc=)", body)
    assert "googleapis" not in body and "gstatic" not in body
    assert not re.search(r'(src|href)="(https?:)?//', body)
    assert "/apidocs/js/apidocs.js" in body
    assert test_client.get("/apidocs/js/apidocs.js").status_code == 200


def test_the_spec_is_openapi_3_1(test_client, settings):
    assert _spec(test_client)["openapi"] == "3.1.0"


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


def _has(test_client, endpoint):
    if endpoint not in test_client.application.view_functions:
        pytest.skip(f"{endpoint} is not installed in this product")


def test_the_spec_says_a_token_goes_in_a_bearer_header(test_client, settings):
    _has(test_client, "apikeys.api_whoami")

    spec = _spec(test_client)

    assert spec["components"]["securitySchemes"][BEARER_SCHEME] == {
        "type": "http",
        "scheme": "bearer",
        "description": spec["components"]["securitySchemes"][BEARER_SCHEME][
            "description"
        ],
    }
    whoami = spec["paths"]["/api/v1/auth/whoami"]["get"]
    assert whoami["security"] == [{BEARER_SCHEME: []}]


def test_the_spec_lists_the_header_aliases_apikeys_accepts(test_client, settings):
    _has(test_client, "apikeys.api_whoami")
    settings(APIKEYS_HEADER_ALIASES=["X-API-Key"])

    spec = _spec(test_client)

    assert spec["components"]["securitySchemes"]["X-API-Key"]["type"] == "apiKey"
    whoami = spec["paths"]["/api/v1/auth/whoami"]["get"]
    assert {"X-API-Key": []} in whoami["security"]


def test_the_token_api_is_documented(test_client, settings):
    _has(test_client, "apikeys.api_create_token")

    create = _spec(test_client)["paths"]["/api/v1/auth/tokens"]["post"]

    assert create["security"] == []
    assert "201" in create["responses"]


def test_every_api_route_of_the_product_is_documented(test_client):
    """In the document of its version: a later one's has its own."""
    from splent_io.splent_feature_apidocs.openapi import api_versions, openapi_path

    app = test_client.application
    documents = {None: _spec(test_client)}
    for version in api_versions(app)[1:]:
        documents[f"/api/{version}/"] = test_client.get(
            f"/api/{version}/openapi.json"
        ).get_json()
    documented = {
        (prefix, path, method)
        for prefix, spec in documents.items()
        for path, operations in spec["paths"].items()
        for method in operations
    }

    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/") or rule.endpoint.endswith(".assets"):
            continue
        if getattr(app.view_functions[rule.endpoint], "openapi", None) is False:
            continue
        prefix = next((p for p in documents if p and rule.rule.startswith(p)), None)
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            key = (prefix, openapi_path(rule.rule), method.lower())
            assert key in documented, rule


def test_the_dataset_upload_takes_a_multipart_form(test_client):
    # dataset_api serves the API when the product has it; dataset else.
    views = test_client.application.view_functions
    if "dataset_api.api_upload_dataset" not in views:
        _has(test_client, "dataset.api_upload_dataset")

    upload = _spec(test_client)["paths"]["/api/v1/datasets/upload"]["post"]

    form = upload["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert form["properties"]["uvl_file"]["format"] == "binary"


def test_the_search_parameters_carry_their_limits(test_client):
    _has(test_client, "explore.api_search")

    search = _spec(test_client)["paths"]["/api/v1/search"]["get"]

    size = next(p for p in search["parameters"] if p["name"] == "size")
    assert size["schema"]["maximum"] == 50


def test_a_docstring_that_is_not_yaml_takes_nothing_down(
    test_client, fresh_spec, monkeypatch, caplog
):
    """A colon in a feature's free text ("description: Only with Prefer:
    respond-async.") made flasgger answer 500 for the whole spec."""
    app = test_client.application
    # An API route when the product has one, any page of a feature else.
    rules = sorted(
        (not r.rule.startswith("/api/"), r.endpoint)
        for r in app.url_map.iter_rules()
        if "." in r.endpoint
        and not r.endpoint.startswith("flasgger.")
        and not r.endpoint.endswith(".assets")
    )
    endpoint = rules[0][1]
    view = app.view_functions[endpoint]
    monkeypatch.setattr(
        view,
        "__doc__",
        "Broken\n---\nresponses:\n  202:\n    description: Only with Prefer: x.\n",
    )
    monkeypatch.delattr(view, "openapi", raising=False)

    with caplog.at_level(logging.WARNING):
        spec = _spec(test_client)

    assert endpoint in caplog.text
    assert spec["openapi"] == "3.1.0"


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
