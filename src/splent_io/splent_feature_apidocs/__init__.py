"""REST API documentation: a Swagger UI at /apidocs/ over the OpenAPI 3.1
document at /apispec_1.json, the addresses uvlhub 2.12 gave them.

The document is generated from the product's routes and from what their
views declare (openapi.py): an ``openapi`` attribute, or the spec block of a
docstring, which is converted from the Swagger 2.0 flasgger read. This
feature only says what the whole API is: its title, description and version
(the APIDOCS_* settings), which paths are the API (APIDOCS_PATHS) and how it
takes a token. The token part comes from apikeys when the product has it:
``Authorization: Bearer`` under the scheme ``bearerAuth``, plus one
``apiKey`` scheme per header the product lists in APIKEYS_HEADER_ALIASES,
named after that header. An operation that needs a token says so::

    security:
      - ApiKeyAuth: []

flasgger keeps the addresses, /apidocs/ and /apispec_1.json, and nothing
else of its own: it parses no docstring (its spec view answers with the
generated document) and draws no page. The page is this feature's
(docs_page, templates/apidocs/index.html), with the Swagger UI it ships
(swagger-ui-dist 5.17.14, an npm dependency in frontend/package.json that
the build copies into assets/dist: flasgger's own is 3.15.1, which reads no
OpenAPI 3.1), its script in assets/js and its style in assets/css. So the
page loads nothing from another site (flasgger's fetched Google's fonts)
and runs no inline script or style, and keeps to the Content-Security-
Policy as the framework sends it. Everything is resolved when the docs are
served, not when the feature loads: the site name and apikeys' settings may
belong to features that load after this one.

The link to the docs is an entry of the menu registry, in the developer
section the framework gives every product, so it does not need apikeys to
be shown.

Each version of the API (the rules under /api/v1/, /api/v2/...) also has a
document of its own, at /api/<version>/openapi.json, with info.version its
number; the page offers each in its top bar. The document of
/apispec_1.json is the first version's and what is under the paths that is
no version: the later versions are in their own.
"""

from flask import abort, current_app, jsonify, request, url_for
from flasgger import Swagger
from flask_babel import lazy_gettext as _l
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.nav.menu_registry import register_menu_item
from splent_framework.services.service_locator import service_proxy

from splent_io.splent_feature_apidocs.config import DEFAULT_TITLE
from splent_io.splent_feature_apidocs.openapi import (
    BEARER_SCHEME,
    DEFAULT_PATHS,
    TOKEN_SCHEME,
    api_versions,
    cached_spec,
)

apidocs_bp = create_blueprint(__name__)

#: What replaces {SITE_NAME} in the title and description.
SITE_NAME_PLACEHOLDER = "{SITE_NAME}"

#: flasgger's endpoint of the spec, the one /apispec_1.json is served by.
SPEC_ENDPOINT = "apispec_1"

#: The Swagger UI the build copies into assets/dist from swagger-ui-dist
#: (frontend/webpack.extra.js), which the page loads instead of flasgger's.
SWAGGER_UI = {
    "swagger_ui_bundle_js": "swagger-ui-bundle.js",
    "swagger_ui_standalone_preset_js": "swagger-ui-standalone-preset.js",
    "swagger_ui_css": "swagger-ui.css",
}

__all__ = ["BEARER_SCHEME", "TOKEN_SCHEME", "apidocs_bp"]

api_token_service = service_proxy("ApiTokenService")


def init_feature(app):
    # flasgger writes the "auth" setting into the page's script as is, so
    # leaving it unset prints Python's None there and the UI's initOAuth call
    # throws. An empty one is the same "no OAuth", valid JS. Its one spec
    # filters every rule out: the document is openapi.py's, so a docstring
    # it cannot read no longer takes the page down.
    swagger = Swagger(
        app,
        template=None,
        config={
            "auth": {},
            "specs": [
                {
                    "endpoint": SPEC_ENDPOINT,
                    "route": f"/{SPEC_ENDPOINT}.json",
                    "rule_filter": lambda rule: False,
                    "model_filter": lambda tag: False,
                }
            ],
        },
        merge=True,
    )
    endpoint = swagger.config.get("endpoint", "flasgger")
    app.view_functions[f"{endpoint}.{SPEC_ENDPOINT}"] = serve_spec
    app.view_functions[f"{endpoint}.apidocs"] = docs_page

    @app.before_request
    def _describe_the_api():
        # Only the docs page, the spec and flasgger's own files are flasgger's
        # blueprint, so every other request pays nothing.
        if request.blueprint == endpoint:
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
        _l("API docs"),
        endpoint="flasgger.apidocs",
        icon="book-open",
        section="developer",
        order=10,
        external=True,
    )


def inject_context_vars(app):
    return {}


def refresh(swagger, config) -> None:
    """Point flasgger's page at what the API is called right now, and at the
    Swagger UI this feature ships."""
    swagger.config["title"] = resolve_title(config)
    for key, filename in SWAGGER_UI.items():
        swagger.config[key] = url_for(
            "apidocs.assets", subfolder="dist", filename=filename
        )


def docs_page():
    """The Swagger UI, at flasgger's address: this feature's page (see the
    module doc), over the document of each version of the API."""
    from flask import render_template

    asset = "apidocs.assets"
    return render_template(
        "apidocs/index.html",
        title=resolve_title(current_app.config),
        documents=documents(current_app),
        **{
            key: url_for(asset, subfolder="dist", filename=filename)
            for key, filename in SWAGGER_UI.items()
        },
    )


def documents(app) -> list[dict]:
    """The definitions the page offers: the first version's document (with
    what is under the paths that is no version), then each later one's."""
    versions = api_versions(app)
    first = versions[0] if versions else "API"
    listed = [{"name": first, "url": url_for(f"flasgger.{SPEC_ENDPOINT}")}]
    for version in versions[1:]:
        listed.append(
            {
                "name": version,
                "url": url_for("apidocs.serve_version_spec", version=version),
            }
        )
    return listed


def serve_spec():
    """The OpenAPI document, in place of the one flasgger built."""
    return jsonify(spec(current_app))


def spec(app) -> dict:
    """The OpenAPI document of ``app``, from its settings now: every
    version of its API but the later ones, which have their own
    (version_spec)."""
    later = [f"/api/{version}/" for version in api_versions(app)[1:]]
    return cached_spec(
        app,
        api_info(app.config),
        security_schemes(),
        api_paths(app.config),
        exclude=later,
    )


@apidocs_bp.route("/api/<version>/openapi.json", methods=["GET"])
def serve_version_spec(version):
    """The OpenAPI document of one version of the API: its rules alone."""
    if version not in api_versions(current_app):
        abort(404)
    info = {**api_info(current_app.config), "version": f"{version[1:]}.0.0"}
    return jsonify(
        cached_spec(
            current_app,
            info,
            security_schemes(),
            api_paths(current_app.config),
            only=f"/api/{version}/",
        )
    )


# The documents are not operations of the API they describe.
serve_version_spec.openapi = False


def api_info(config) -> dict:
    """The document's info: what the API is called, what it is for and its
    version."""
    info = {
        "title": resolve_title(config),
        "version": str(config.get("APIDOCS_VERSION") or "1.0.0"),
    }
    description = _with_site_name(str(config.get("APIDOCS_DESCRIPTION") or ""), config)
    if description:
        info["description"] = description
    return info


def api_paths(config) -> tuple[str, ...]:
    """APIDOCS_PATHS: the prefixes of the rules documented even when their
    views declare nothing. A comma separated string is read as a list."""
    value = config.get("APIDOCS_PATHS")
    if value is None:
        return DEFAULT_PATHS
    if isinstance(value, str):
        value = value.split(",")
    return tuple(str(prefix).strip() for prefix in value if str(prefix).strip())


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


def security_schemes() -> dict:
    """How the API takes a token, as apikeys reads one, as OpenAPI security
    schemes. Empty without apikeys, whose absence means the product's API
    takes no token at all."""
    try:
        aliases = api_token_service.header_aliases()
    except KeyError:
        return {}
    except AttributeError:
        # An apikeys older than ApiTokenService.header_aliases reads the
        # token from Authorization: Bearer alone, so that is all there is to
        # document. Pinning it must not take the docs page down.
        aliases = []
    schemes = {
        BEARER_SCHEME: {
            "type": "http",
            "scheme": "bearer",
            "description": "The API token, written after Bearer and a space",
        }
    }
    for header in aliases:
        schemes[header] = {
            "type": "apiKey",
            "in": "header",
            "name": header,
            "description": "The same API token, sent as it is",
        }
    return schemes
