"""Unit tests for the API docs configuration."""

from splent_io.splent_feature_apidocs import SWAGGER_TEMPLATE


def test_the_template_is_uvlhubs():
    assert SWAGGER_TEMPLATE["swagger"] == "2.0"
    assert SWAGGER_TEMPLATE["security"] == [{"ApiKeyAuth": []}]
    assert SWAGGER_TEMPLATE["securityDefinitions"]["ApiKeyAuth"]["in"] == "header"
