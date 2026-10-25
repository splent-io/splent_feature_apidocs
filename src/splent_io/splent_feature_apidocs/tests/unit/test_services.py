"""Unit tests for what the docs say about the API: the title, description
and version from the settings, the paths that are the API, and the token
schemes from apikeys."""

import pytest

from splent_io.splent_feature_apidocs import (
    BEARER_SCHEME,
    api_info,
    api_paths,
    resolve_title,
    security_schemes,
)


@pytest.fixture
def app_ctx(test_app):
    with test_app.app_context():
        yield test_app


class _ApiTokenService:
    """What apidocs asks of apikeys' ApiTokenService: the headers besides
    Authorization that carry a token, from APIKEYS_HEADER_ALIASES."""

    @staticmethod
    def header_aliases():
        from flask import current_app

        return list(current_app.config.get("APIKEYS_HEADER_ALIASES") or [])


@pytest.fixture
def with_apikeys(test_app, monkeypatch):
    """A product with apikeys, whether or not this app installed it."""
    monkeypatch.setitem(test_app.splent_services, "ApiTokenService", _ApiTokenService)


@pytest.fixture
def no_aliases(test_app, monkeypatch, with_apikeys):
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


def test_an_empty_description_is_left_out():
    info = api_info({"APIDOCS_DESCRIPTION": ""})
    assert "description" not in info


def test_the_description_and_version_come_from_the_settings():
    info = api_info(
        {
            "SITE_NAME": "Reports",
            "APIDOCS_DESCRIPTION": "Everything {SITE_NAME} publishes.",
            "APIDOCS_VERSION": "2.1.0",
        }
    )

    assert info["description"] == "Everything Reports publishes."
    assert info["version"] == "2.1.0"


# ── the paths that are the API ───────────────────────────────────────


def test_the_api_is_under_api_unless_the_product_says(app_ctx):
    assert api_paths({}) == ("/api/",)
    assert api_paths({"APIDOCS_PATHS": ["/api/", "/v2/"]}) == ("/api/", "/v2/")


def test_a_comma_separated_string_is_a_list():
    assert api_paths({"APIDOCS_PATHS": "/api/, /v2/"}) == ("/api/", "/v2/")


# ── how the API takes a token ────────────────────────────────────────


def test_a_token_goes_in_a_bearer_header(app_ctx, no_aliases):
    schemes = security_schemes()

    assert list(schemes) == [BEARER_SCHEME]
    assert schemes[BEARER_SCHEME] == {
        "type": "http",
        "scheme": "bearer",
        "description": schemes[BEARER_SCHEME]["description"],
    }
    assert "Bearer" in schemes[BEARER_SCHEME]["description"]


def test_each_header_alias_gets_an_api_key_scheme(
    app_ctx, test_app, monkeypatch, with_apikeys
):
    monkeypatch.setitem(test_app.config, "APIKEYS_HEADER_ALIASES", ["X-API-Key"])

    schemes = security_schemes()

    assert list(schemes) == [BEARER_SCHEME, "X-API-Key"]
    assert schemes["X-API-Key"]["type"] == "apiKey"
    assert schemes["X-API-Key"]["name"] == "X-API-Key"
    assert schemes["X-API-Key"]["in"] == "header"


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

    assert list(security_schemes()) == [BEARER_SCHEME]


def test_without_apikeys_the_api_takes_no_token(app_ctx, without_apikeys):
    assert security_schemes() == {}
