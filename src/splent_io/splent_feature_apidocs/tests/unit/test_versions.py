"""One document for each version of the API (openapi.py): the rules under
its prefix alone, and the later versions out of the first's."""

from flask import Blueprint, Flask

from splent_io.splent_feature_apidocs.openapi import (
    api_versions,
    build_spec,
    cached_spec,
)

INFO = {"title": "Reports REST API", "version": "1.0.0"}


def _app():
    app = Flask(__name__)
    bp = Blueprint("reports", __name__)
    for rule in ("/api/v1/reports", "/api/v2/reports", "/api/v10/reports", "/api/ping"):
        bp.add_url_rule(rule, rule.replace("/", "_"), lambda: "")
    app.register_blueprint(bp)
    return app


def test_the_versions_are_read_off_the_rules_in_their_order():
    assert api_versions(_app()) == ["v1", "v2", "v10"]


def test_a_version_has_its_rules_alone():
    spec = build_spec(_app(), INFO, {}, only="/api/v2/")

    assert list(spec["paths"]) == ["/api/v2/reports"]


def test_the_later_versions_are_left_out_of_the_first():
    spec = build_spec(_app(), INFO, {}, exclude=["/api/v2/", "/api/v10/"])

    assert sorted(spec["paths"]) == ["/api/ping", "/api/v1/reports"]


def test_each_part_is_kept_apart():
    app = _app()

    whole = cached_spec(app, INFO, {})
    second = cached_spec(app, INFO, {}, only="/api/v2/")

    assert whole is not second
    assert cached_spec(app, INFO, {}, only="/api/v2/") is second
