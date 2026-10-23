"""REST API documentation, served by flasgger at /apidocs.

flasgger reads the OpenAPI blocks in the docstrings of every view the app
registers, so a feature documents its API by writing them and this feature
only says what the whole API is: its title, description and version (the
APIDOCS_* settings) and how it takes a token. The token part comes from
apikeys when the product has it: ``Authorization: Bearer`` under the scheme
``ApiKeyAuth``, plus one scheme per header the product lists in
APIKEYS_HEADER_ALIASES, named after that header. An operation that needs a
token says so in its docstring::

    security:
      - ApiKeyAuth: []

Everything is resolved when the docs are served, not when the feature loads:
the site name and apikeys' settings may belong to features that load after
this one.

The link to the docs is an entry of the menu registry, in the developer
section the framework gives every product, so it does not need apikeys to
be shown.
"""

from flask import current_app, request
from flasgger import Swagger
from flask_babel import lazy_gettext as _l
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.nav.menu_registry import register_menu_item
from splent_framework.services.service_locator import service_proxy

from splent_io.splent_feature_apidocs.config import DEFAULT_TITLE

apidocs_bp = create_blueprint(__name__)

#: The security scheme an operation names when it needs an API token.
TOKEN_SCHEME = "ApiKeyAuth"

#: What replaces {SITE_NAME} in the title and description.
SITE_NAME_PLACEHOLDER = "{SITE_NAME}"

api_token_service = service_proxy("ApiTokenService")


def init_feature(app):
    # flasgger writes the "auth" setting into the page's script as is, so
    # leaving it unset prints Python's None there and the UI's initOAuth call
    # throws. An empty one is the same "no OAuth", valid JS.
    swagger = Swagger(app, template=None, config={"auth": {}}, merge=True)

    @app.before_request
    def _describe_the_api():
        # Only the docs page, the spec and flasgger's own files are flasgger's
        # blueprint, so every other request pays nothing.
        if request.blueprint == swagger.config.get("endpoint", "flasgger"):
            refresh(swagger, current_app.config)

    register_menus()


def register_menus():
    """The link to the docs, first in the developer section of the sidebar.

    It opens in a new tab, since the Swagger UI is a page of its own outside
    the application shell. hooks.py still draws it in apikeys' developer
    slot for one minor, for the shells that fill their sidebar from hooks.
    """
    register_menu_item(
        "apidocs",
        _l("Read the API docs"),
        endpoint="flasgger.apidocs",
        icon="book-open",
        section="developer",
        order=10,
        external=True,
    )


def inject_context_vars(app):
    return {}


def refresh(swagger, config) -> None:
    """Point flasgger at what the API is right now.

    flasgger keeps the spec it built (outside debug), so a change of the
    template also drops that copy and the next request builds it again.
    """
    template = build_template(config)
    swagger.config["title"] = template["info"]["title"]
    if swagger.template != template:
        swagger.template = template
        swagger.apispecs.clear()


def build_template(config) -> dict:
    """The top of the spec: what the API is called and how it takes a token."""
    info = {
        "title": resolve_title(config),
        "version": str(config.get("APIDOCS_VERSION") or "1.0.0"),
    }
    description = _with_site_name(str(config.get("APIDOCS_DESCRIPTION") or ""), config)
    if description:
        info["description"] = description
    template = {"swagger": "2.0", "info": info}
    definitions = security_definitions()
    if definitions:
        template["securityDefinitions"] = definitions
        # Alternatives: any one of them is enough.
        template["security"] = [{name: []} for name in definitions]
    return template


def resolve_title(config) -> str:
    """APIDOCS_TITLE with the site name in, or "REST API" for a product that
    keeps the default and has no site name."""
    title = str(config.get("APIDOCS_TITLE") or DEFAULT_TITLE)
    return _with_site_name(title, config) or "REST API"


def _with_site_name(text: str, config) -> str:
    if SITE_NAME_PLACEHOLDER not in text:
        return text.strip()
    site_name = str(config.get("SITE_NAME") or "").strip()
    if site_name:
        return text.replace(SITE_NAME_PLACEHOLDER, site_name).strip()
    # No site name: drop the placeholder and the space it leaves behind.
    return " ".join(text.replace(SITE_NAME_PLACEHOLDER, "").split())


def security_definitions() -> dict:
    """How the API takes a token, as apikeys reads one. Empty without apikeys,
    whose absence means the product's API takes no token at all."""
    try:
        aliases = api_token_service.header_aliases()
    except KeyError:
        return {}
    except AttributeError:
        # An apikeys older than ApiTokenService.header_aliases reads the
        # token from Authorization: Bearer alone, so that is all there is to
        # document. Pinning it must not take the docs page down.
        aliases = []
    definitions = {
        TOKEN_SCHEME: {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "The API token, written after Bearer and a space",
        }
    }
    for header in aliases:
        definitions[header] = {
            "type": "apiKey",
            "in": "header",
            "name": header,
            "description": "The same API token, sent as it is",
        }
    return definitions
