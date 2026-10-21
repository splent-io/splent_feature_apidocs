"""Unit tests for what the docs say about the API: the title, description
and version from the settings, and the token schemes from apikeys."""

import pytest

from splent_io.splent_feature_apidocs import (
    TOKEN_SCHEME,
    build_template,
    resolve_title,
    security_definitions,
)


@pytest.fixture
def app_ctx(test_app):
    with test_app.app_context():
        yield test_app


@pytest.fixture
def no_aliases(test_app, monkeypatch):
    monkeypatch.setitem(test_app.config, "APIKEYS_HEADER_ALIASES", [])


@pytest.fixture
def without_apikeys(test_app, monkeypatch):
    """A product that does not install apikeys."""
    monkeypatch.delitem(test_app.splent_services, "ApiTokenService", raising=False)


# ── title, description and version ───────────────────────────────────


def test_the_default_title_names_the_site():
    assert resolve_title({"SITE_NAME": "Reports"}) == "Reports REST API"


def test_without_a_site_name_the_default_title_is_plain():
    assert resolve_title({}) == "REST API"
    assert resolve_title({"SITE_NAME": "  "}) == "REST API"


def test_a_title_of_the_product_is_used_as_written():
    config = {"APIDOCS_TITLE": "Reports API (v2)", "SITE_NAME": "ignored"}
    assert resolve_title(config) == "Reports API (v2)"


def test_the_site_name_goes_wherever_the_product_puts_it():
    config = {"APIDOCS_TITLE": "The {SITE_NAME} API", "SITE_NAME": "Reports"}
    assert resolve_title(config) == "The Reports API"


def test_an_empty_description_is_left_out(app_ctx, no_aliases):
    info = build_template({"APIDOCS_DESCRIPTION": ""})["info"]
    assert "description" not in info


def test_the_description_and_version_come_from_the_settings(app_ctx, no_aliases):
    info = build_template(
        {
            "SITE_NAME": "Reports",
            "APIDOCS_DESCRIPTION": "Everything {SITE_NAME} publishes.",
            "APIDOCS_VERSION": "2.1.0",
        }
    )["info"]

    assert info["description"] == "Everything Reports publishes."
    assert info["version"] == "2.1.0"


def test_the_spec_is_swagger_two(app_ctx, no_aliases):
    assert build_template({})["swagger"] == "2.0"


# ── how the API takes a token ────────────────────────────────────────


def test_a_token_goes_in_the_authorization_header(app_ctx, no_aliases):
    definitions = security_definitions()

    assert list(definitions) == [TOKEN_SCHEME]
    assert definitions[TOKEN_SCHEME] == {
        "type": "apiKey",
        "in": "header",
        "name": "Authorization",
        "description": definitions[TOKEN_SCHEME]["description"],
    }
    assert "Bearer" in definitions[TOKEN_SCHEME]["description"]


def test_each_header_alias_gets_its_own_scheme(app_ctx, test_app, monkeypatch):
    monkeypatch.setitem(test_app.config, "APIKEYS_HEADER_ALIASES", ["X-API-Key"])

    definitions = security_definitions()

    assert list(definitions) == [TOKEN_SCHEME, "X-API-Key"]
    assert definitions["X-API-Key"]["name"] == "X-API-Key"
    assert definitions["X-API-Key"]["in"] == "header"


def test_any_scheme_is_enough(app_ctx, test_app, monkeypatch):
    monkeypatch.setitem(test_app.config, "APIKEYS_HEADER_ALIASES", ["X-API-Key"])

    template = build_template({})

    assert template["security"] == [{TOKEN_SCHEME: []}, {"X-API-Key": []}]


def test_an_older_apikeys_documents_the_bearer_header_alone(
    app_ctx, test_app, monkeypatch
):
    """An apikeys without header_aliases still reads Authorization: Bearer."""

    class OlderApiTokenService:
        pass

    monkeypatch.setitem(test_app.config, "APIKEYS_HEADER_ALIASES", ["X-API-Key"])
    monkeypatch.setitem(
        test_app.splent_services, "ApiTokenService", OlderApiTokenService
    )

    definitions = security_definitions()

    assert list(definitions) == [TOKEN_SCHEME]
    assert build_template({})["security"] == [{TOKEN_SCHEME: []}]


def test_without_apikeys_the_api_takes_no_token(app_ctx, without_apikeys):
    template = build_template({})

    assert security_definitions() == {}
    assert "securityDefinitions" not in template
    assert "security" not in template
