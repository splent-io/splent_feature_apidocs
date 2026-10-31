"""The document of each version of the product's API, at
/api/<version>/openapi.json, and the first's without the later ones."""

import pytest


@pytest.fixture
def fresh_spec(test_client):
    test_client.application.extensions.pop("splent_apidocs", None)
    yield
    test_client.application.extensions.pop("splent_apidocs", None)


def _versions(test_client):
    from splent_io.splent_feature_apidocs.openapi import api_versions

    return api_versions(test_client.application)


def test_each_later_version_has_a_document_of_its_own(test_client, fresh_spec):
    later = _versions(test_client)[1:]
    if not later:
        pytest.skip("the product serves one version of its API")
    first = test_client.get("/apispec_1.json").get_json()

    for version in later:
        response = test_client.get(f"/api/{version}/openapi.json")
        assert response.status_code == 200
        document = response.get_json()
        assert document["info"]["version"] == f"{version[1:]}.0.0"
        assert document["paths"]
        assert all(path.startswith(f"/api/{version}/") for path in document["paths"])
        assert not any(path.startswith(f"/api/{version}/") for path in first["paths"])


def test_a_version_the_api_does_not_have_is_a_404_problem(test_client):
    response = test_client.get("/api/v999/openapi.json")

    assert response.status_code == 404
    assert response.mimetype == "application/problem+json"
