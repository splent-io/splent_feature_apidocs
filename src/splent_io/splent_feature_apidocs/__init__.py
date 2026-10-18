"""uvlhub's REST API documentation, served by flasgger at /apidocs.

flasgger reads the OpenAPI blocks in the docstrings of every view the app
registers (the dataset API writes them), so this feature only configures it
the way uvlhub did and links it from the Developer section of the sidebar.
"""

from flasgger import Swagger
from splent_framework.blueprints.base_blueprint import create_blueprint

apidocs_bp = create_blueprint(__name__)

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "UVLHub Rest API (v1)",
        "description": "API to access datasets, files and metadata.",
        "version": "1.0.0",
    },
    "securityDefinitions": {
        "ApiKeyAuth": {"type": "apiKey", "name": "X-API-Key", "in": "header"}
    },
    "security": [{"ApiKeyAuth": []}],
}


def init_feature(app):
    # flasgger writes the "auth" setting into the page's script as is, so
    # leaving it unset (uvlhub did) prints Python's None there and the UI's
    # initOAuth call throws. An empty one is the same "no OAuth", valid JS.
    Swagger(app, template=SWAGGER_TEMPLATE, config={"auth": {}}, merge=True)


def inject_context_vars(app):
    return {}
