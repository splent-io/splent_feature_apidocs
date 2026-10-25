"""The OpenAPI 3.1 document generated from an app's routes (openapi.py,
AP-6), on an app of its own so each test says exactly what it serves."""

import logging

import pytest
from flask import Blueprint, Flask

from splent_io.splent_feature_apidocs.openapi import (
    BEARER_SCHEME,
    OPENAPI_VERSION,
    build_spec,
    cached_spec,
    openapi_path,
)

INFO = {"title": "Reports REST API", "version": "1.0.0"}
SCHEMES = {
    BEARER_SCHEME: {"type": "http", "scheme": "bearer"},
    "X-API-Key": {"type": "apiKey", "in": "header", "name": "X-API-Key"},
}


@pytest.fixture
def app():
    return Flask(__name__)


def _route(app, rule, view, methods=("GET",), blueprint="reports"):
    bp = Blueprint(blueprint, __name__)
    bp.add_url_rule(rule, view.__name__, view, methods=list(methods))
    app.register_blueprint(bp)


def _operation(app, path, method="get", schemes=SCHEMES):
    return build_spec(app, INFO, schemes)["paths"][path][method]


# ── The route itself ─────────────────────────────────────────────────


def test_the_document_is_openapi_3_1_with_the_info_given(app):
    spec = build_spec(app, INFO, {})

    assert spec["openapi"] == OPENAPI_VERSION == "3.1.0"
    assert spec["info"] == INFO


def test_a_rule_becomes_an_openapi_path():
    assert openapi_path("/api/v1/reports/<int:report_id>/files/<path:name>") == (
        "/api/v1/reports/{report_id}/files/{name}"
    )


def test_an_api_route_that_declares_nothing_is_documented_from_its_rule(app):
    def report(report_id):
        """Read one report.

        Internal: the cache is warmed by the indexer.
        """

    _route(app, "/api/v1/reports/<int:report_id>", report)

    operation = _operation(app, "/api/v1/reports/{report_id}")

    assert operation["operationId"] == "reports.report"
    assert operation["summary"] == "Read one report."
    assert operation["tags"] == ["reports"]
    assert operation["parameters"] == [
        {
            "name": "report_id",
            "in": "path",
            "required": True,
            "schema": {"type": "integer"},
        }
    ]
    # A docstring without a spec block is a note to whoever reads the code.
    assert "description" not in operation
    assert "responses" in operation


def test_a_route_outside_the_api_paths_needs_a_declaration(app):
    def page():
        """A page."""

    _route(app, "/reports", page)

    assert "/reports" not in build_spec(app, INFO, {})["paths"]


def test_the_api_paths_are_the_products(app):
    def page():
        """A page."""

    _route(app, "/v2/reports", page)

    assert "/v2/reports" in build_spec(app, INFO, {}, paths=("/v2/",))["paths"]


def test_head_and_options_are_left_out(app):
    def reports():
        """Every report."""

    _route(app, "/api/reports", reports, methods=("GET", "POST"))

    operations = build_spec(app, INFO, {})["paths"]["/api/reports"]
    assert sorted(operations) == ["get", "post"]
    assert operations["get"]["operationId"] == "reports.reports.get"


def test_flasgger_and_asset_routes_are_never_documented(app):
    def assets(subfolder, filename):
        """An asset."""

    def apispec_1():
        """
        The spec
        ---
        tags: [flasgger]
        """

    _route(app, "/api/reports/<subfolder>/<path:filename>", assets)
    _route(app, "/api/apispec_1.json", apispec_1, blueprint="flasgger")

    assert build_spec(app, INFO, {})["paths"] == {}


# ── What the view declares ───────────────────────────────────────────


def test_an_openapi_attribute_is_the_operation(app):
    def search():
        """Search."""

    search.openapi = {
        "tags": ["Search"],
        "parameters": [
            {"name": "q", "in": "query", "schema": {"type": "string", "maxLength": 200}}
        ],
        "responses": {200: {"description": "The results"}},
    }
    _route(app, "/api/search", search)

    operation = _operation(app, "/api/search")

    assert operation["tags"] == ["Search"]
    assert operation["parameters"][0]["schema"] == {"type": "string", "maxLength": 200}
    assert operation["responses"] == {"200": {"description": "The results"}}
    # The declaration itself is never changed.
    assert 200 in search.openapi["responses"]


def test_an_openapi_attribute_may_say_one_operation_per_method(app):
    def reports():
        """Reports."""

    reports.openapi = {"get": {"summary": "List them"}, "post": False}
    _route(app, "/api/reports", reports, methods=("GET", "POST"))

    operations = build_spec(app, INFO, {})["paths"]["/api/reports"]
    assert operations["get"]["summary"] == "List them"
    assert "post" not in operations


def test_openapi_false_keeps_a_route_out(app):
    def internal():
        """Internal."""

    internal.openapi = False
    _route(app, "/api/internal", internal)

    assert "/api/internal" not in build_spec(app, INFO, {})["paths"]


def test_a_docstring_block_documents_a_route_anywhere(app):
    def export():
        """
        Export a report
        ---
        tags:
          - Reports
        responses:
          200:
            description: The file
        """

    _route(app, "/reports/export", export)

    operation = _operation(app, "/reports/export")
    assert operation["summary"] == "Export a report"
    assert operation["tags"] == ["Reports"]


# ── A block that is not valid YAML ───────────────────────────────────


def test_a_block_that_is_not_yaml_is_logged_and_the_rest_documented(app, caplog):
    """dataset's free text said "description: Only with Prefer: respond-async.",
    which YAML reads as a second mapping, and flasgger answered 500 for the
    whole spec."""

    def publish(dataset_id):
        """
        Publish a version
        ---
        responses:
          202:
            description: Only with Prefer: respond-async. It is under way.
        """

    def search():
        """
        Search
        ---
        responses:
          200:
            description: The results
        """

    _route(app, "/api/v1/datasets/<int:dataset_id>/publish", publish, ("POST",))
    _route(app, "/api/v1/search", search, blueprint="explore")

    with caplog.at_level(logging.WARNING):
        spec = build_spec(app, INFO, {})

    assert "reports.publish" in caplog.text
    assert "/api/v1/search" in spec["paths"]
    # Documented from its route alone: the summary, the typed parameter.
    operation = spec["paths"]["/api/v1/datasets/{dataset_id}/publish"]["post"]
    assert operation["summary"] == "Publish a version"
    assert operation["parameters"][0]["schema"] == {"type": "integer"}


def test_a_block_that_is_not_a_mapping_is_ignored(app, caplog):
    def odd():
        """
        Odd
        ---
        - just a list
        """

    _route(app, "/api/odd", odd)

    with caplog.at_level(logging.WARNING):
        operation = _operation(app, "/api/odd")

    assert operation["summary"] == "Odd"
    assert "reports.odd" in caplog.text


# ── Swagger 2.0 blocks, as OpenAPI 3.1 ───────────────────────────────


def test_parameters_carry_their_limits_in_a_schema(app):
    def search():
        """
        Search
        ---
        parameters:
          - {name: q, in: query, type: string, maxLength: 200, description: Words}
          - {name: size, in: query, type: integer, minimum: 1, maximum: 50, default: 10}
          - {name: type, in: query, type: string, enum: [dataset, hubfile]}
        """

    _route(app, "/api/search", search)

    q, size, kind = _operation(app, "/api/search")["parameters"]
    assert q == {
        "name": "q",
        "in": "query",
        "description": "Words",
        "schema": {"type": "string", "maxLength": 200},
    }
    assert size["schema"] == {
        "type": "integer",
        "minimum": 1,
        "maximum": 50,
        "default": 10,
    }
    assert kind["schema"] == {"type": "string", "enum": ["dataset", "hubfile"]}


def test_form_fields_and_a_file_become_a_multipart_body(app):
    def upload():
        """
        Upload
        ---
        consumes:
          - multipart/form-data
          - application/json
        parameters:
          - {name: title, in: formData, type: string, required: true}
          - {name: uvl_file, in: formData, type: file, description: The model}
          - {name: Idempotency-Key, in: header, type: string}
        """

    _route(app, "/api/upload", upload, ("POST",))

    operation = _operation(app, "/api/upload", "post")
    content = operation["requestBody"]["content"]
    form = content["multipart/form-data"]["schema"]
    assert form["required"] == ["title"]
    assert form["properties"]["uvl_file"] == {
        "type": "string",
        "format": "binary",
        "description": "The model",
    }
    # A file is a form's; the JSON body carries the rest.
    assert set(content["application/json"]["schema"]["properties"]) == {"title"}
    assert operation["parameters"] == [
        {"name": "Idempotency-Key", "in": "header", "schema": {"type": "string"}}
    ]


def test_a_body_parameter_becomes_a_json_body(app):
    def create():
        """
        Create
        ---
        parameters:
          - name: payload
            in: body
            required: true
            schema:
              $ref: '#/definitions/Report'
        definitions:
          Report:
            type: object
            properties:
              title: {type: string, x-nullable: true}
        """

    _route(app, "/api/create", create, ("POST",))

    spec = build_spec(app, INFO, {})
    body = spec["paths"]["/api/create"]["post"]["requestBody"]
    assert body["required"] is True
    assert body["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/Report"
    }
    assert spec["components"]["schemas"]["Report"]["properties"]["title"] == {
        "type": ["string", "null"]
    }


def test_responses_carry_their_schema_as_content(app):
    def detail():
        """
        Detail
        ---
        responses:
          200:
            description: The report
            schema:
              type: object
              properties:
                doi: {type: string, nullable: true}
            examples:
              application/json: {doi: "10.5072/x"}
          404:
            description: Not found
        """

    _route(app, "/api/detail", detail)

    responses = _operation(app, "/api/detail")["responses"]
    media = responses["200"]["content"]["application/json"]
    assert media["schema"]["properties"]["doi"] == {"type": ["string", "null"]}
    assert media["example"] == {"doi": "10.5072/x"}
    assert responses["404"] == {"description": "Not found"}


def test_openapi_3_content_in_a_block_is_kept(app):
    def published():
        """
        Published
        ---
        responses:
          200:
            description: Done
            content:
              application/json:
                schema:
                  type: object
                  properties:
                    concept_doi: {type: string, nullable: true}
        """

    _route(app, "/api/published", published)

    schema = _operation(app, "/api/published")["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    assert schema["properties"]["concept_doi"] == {"type": ["string", "null"]}


# ── Tokens ───────────────────────────────────────────────────────────


def _secured(app):
    def mine():
        """
        Mine
        ---
        security:
          - ApiKeyAuth: []
        """

    _route(app, "/api/mine", mine)


def test_a_token_requirement_takes_any_scheme_the_product_has(app):
    _secured(app)

    spec = build_spec(app, INFO, SCHEMES)

    assert spec["paths"]["/api/mine"]["get"]["security"] == [
        {BEARER_SCHEME: []},
        {"X-API-Key": []},
    ]
    assert spec["components"]["securitySchemes"] == SCHEMES


def test_without_token_schemes_no_requirement_is_written(app):
    _secured(app)

    spec = build_spec(app, INFO, {})

    assert "security" not in spec["paths"]["/api/mine"]["get"]
    assert "components" not in spec


# ── apikeys, which declares nothing yet ──────────────────────────────


def test_apikeys_token_api_is_described_until_it_declares_its_own(app):
    def api_create_token():
        """Exchange an email and password for a token, shown once.

        Internal notes on the throttle.
        """

    def api_whoami():
        """Identity behind the presenting token."""

    _route(app, "/api/v1/auth/tokens", api_create_token, ("POST",), "apikeys")
    app.add_url_rule("/api/v1/auth/whoami", "apikeys.api_whoami", api_whoami)

    spec = build_spec(app, INFO, SCHEMES)

    create = spec["paths"]["/api/v1/auth/tokens"]["post"]
    assert create["security"] == []
    assert create["requestBody"]["content"]["application/json"]["schema"][
        "required"
    ] == ["email", "password"]
    assert "201" in create["responses"]
    whoami = spec["paths"]["/api/v1/auth/whoami"]["get"]
    assert {BEARER_SCHEME: []} in whoami["security"]


def test_a_declaration_of_the_view_wins_over_what_apidocs_knows(app):
    def api_whoami():
        """Who."""

    api_whoami.openapi = {"summary": "Declared by apikeys"}
    _route(app, "/api/v1/auth/whoami", api_whoami, blueprint="apikeys")

    assert _operation(app, "/api/v1/auth/whoami")["summary"] == "Declared by apikeys"


# ── Built once per change ────────────────────────────────────────────


def test_the_document_is_built_again_when_its_settings_change(app):
    first = cached_spec(app, INFO, {})
    assert cached_spec(app, INFO, {}) is first

    changed = cached_spec(app, {**INFO, "title": "Other"}, {})

    assert changed is not first
    assert changed["info"]["title"] == "Other"
