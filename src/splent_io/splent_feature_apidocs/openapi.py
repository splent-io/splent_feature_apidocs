"""The OpenAPI 3.1 document of the product's API, generated from its routes
and from what their views declare (AP-6).

flasgger built a Swagger 2.0 spec by parsing the docstring of every view as
YAML, and one docstring it could not read (a colon in a description, which
is free text to whoever wrote it) answered 500 for the whole spec and the
docs page with it. This builds the document from the url_map instead:

* **The route itself.** Every rule under one of APIDOCS_PATHS ("/api/" by
  default) is an operation, with its path parameters typed from their
  converters (``<int:id>`` is an integer), its tag from its blueprint and
  its summary from the first line of its docstring. Nothing else of a
  docstring without a spec block is published: it is a note to whoever
  reads the code.
* **What the view declares**, by precedence:

  1. an ``openapi`` attribute: an OpenAPI 3.1 operation as data, or one per
     method keyed by the lowercase method name. ``False`` keeps the route
     out of the document. A feature sets it without importing apidocs::

         @explore_bp.route("/api/v1/search")
         def api_search():
             ...

         api_search.openapi = {
             "tags": ["Search"],
             "parameters": [
                 {"name": "q", "in": "query",
                  "schema": {"type": "string", "maxLength": 200}},
             ],
             "responses": {"200": {"description": "The results"}},
         }

  2. the block after ``---`` in its docstring, the Swagger 2.0 operation
     flasgger read (``type`` on each parameter, ``in: formData``,
     ``consumes``), converted to OpenAPI 3.1. A block that is not valid
     YAML is logged with the endpoint it belongs to, and the route is
     documented from what the route itself says;
  3. what apidocs knows of a feature that declares nothing yet
     (known_operations.py).

* **How the API takes a token**, from apikeys when the product has it:
  ``bearerAuth`` (``Authorization: Bearer``) and one ``apiKey`` scheme per
  header in APIKEYS_HEADER_ALIASES. An operation that says
  ``security: [{ApiKeyAuth: []}]``, the name the docstrings use, takes any
  of them.

The document is the same for every request until the settings it is built
from change, so it is built once per change (cached_spec).
"""

import copy
import inspect
import logging
import re

import yaml

logger = logging.getLogger(__name__)

OPENAPI_VERSION = "3.1.0"

#: The security scheme a declaration names when its operation needs a token.
#: It stands for every way the product takes one (security_schemes).
TOKEN_SCHEME = "ApiKeyAuth"
#: The scheme of a token sent as ``Authorization: Bearer <token>``.
BEARER_SCHEME = "bearerAuth"

#: The rules whose views document nothing still go in when under these.
DEFAULT_PATHS = ("/api/",)

_METHODS = ("get", "put", "post", "delete", "patch")
_IGNORED_ENDPOINTS = ("static",)
_IGNORED_BLUEPRINTS = ("flasgger",)

# What a Swagger 2.0 parameter says about its value, which OpenAPI 3 moves
# into the parameter's schema.
_SCHEMA_KEYS = (
    "type",
    "format",
    "items",
    "enum",
    "default",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "pattern",
    "minItems",
    "maxItems",
    "uniqueItems",
    "multipleOf",
)
_PARAMETER_KEYS = ("name", "in", "description", "required", "deprecated", "example")
_FORM_TYPES = ("multipart/form-data", "application/x-www-form-urlencoded")

_CONVERTERS = {
    "int": {"type": "integer"},
    "float": {"type": "number"},
    "uuid": {"type": "string", "format": "uuid"},
}
_RULE_ARGUMENT = re.compile(r"<(?:(?P<converter>\w+)(?:\([^)]*\))?:)?(?P<name>\w+)>")


# ── The document ─────────────────────────────────────────────────────────


def build_spec(
    app, info: dict, schemes: dict, paths=DEFAULT_PATHS, only=None, exclude=()
) -> dict:
    """The OpenAPI document of ``app``'s API.

    ``info`` is its info object (title, version, description), ``schemes``
    the security schemes the product takes a token by (empty without
    apikeys), ``paths`` the prefixes of the rules documented even when
    their views declare nothing. ``only`` keeps the rules under that prefix
    alone (one version of the API, /api/v2/), and ``exclude`` leaves out
    the rules under any of its prefixes (the other versions).
    """
    document = {
        "openapi": OPENAPI_VERSION,
        "info": dict(info),
        "paths": {},
    }
    components: dict = {}
    tags: set[str] = set()
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: (r.rule, r.endpoint)):
        if _ignored(rule) or not _within(rule.rule, only, exclude):
            continue
        view = app.view_functions.get(rule.endpoint)
        if view is None:
            continue
        under_paths = any(rule.rule.startswith(prefix) for prefix in paths)
        for method in sorted(m.lower() for m in rule.methods or ()):
            if method not in _METHODS:
                continue
            operation = operation_for(rule, method, view, under_paths, components)
            if operation is None:
                continue
            _apply_security(operation, schemes)
            tags.update(operation.get("tags", ()))
            document["paths"].setdefault(openapi_path(rule.rule), {})[method] = (
                operation
            )
    if schemes:
        components["securitySchemes"] = copy.deepcopy(schemes)
    if components:
        document["components"] = components
    if tags:
        document["tags"] = [{"name": tag} for tag in sorted(tags)]
    return document


def cached_spec(
    app, info: dict, schemes: dict, paths=DEFAULT_PATHS, only=None, exclude=()
) -> dict:
    """build_spec, kept in ``app.extensions`` until the settings it reads
    change, one for each part of the API it documents. The url_map does not
    change once the app serves."""
    key = repr((sorted(info.items()), sorted(schemes.items()), tuple(paths)))
    part = repr((only, tuple(exclude)))
    cache = app.extensions.setdefault("splent_apidocs", {}).setdefault(part, {})
    if cache.get("key") != key:
        cache["spec"] = build_spec(app, info, schemes, paths, only, exclude)
        cache["key"] = key
    return cache["spec"]


#: The prefix of a version of the API: /api/v2/.
VERSION_PREFIX = re.compile(r"^/api/(v\d+)/")


def api_versions(app) -> list[str]:
    """The versions of the API the app serves, by the prefix of their
    rules (/api/v1/, /api/v2/), in their order."""
    found = set()
    for rule in app.url_map.iter_rules():
        match = VERSION_PREFIX.match(rule.rule)
        if match and not _ignored(rule):
            found.add(match.group(1))
    return sorted(found, key=lambda version: int(version[1:]))


def _within(rule: str, only, exclude) -> bool:
    if only and not rule.startswith(only):
        return False
    return not any(rule.startswith(prefix) for prefix in exclude)


def _ignored(rule) -> bool:
    endpoint = rule.endpoint
    if endpoint in _IGNORED_ENDPOINTS or endpoint.endswith(".assets"):
        return True
    return endpoint.partition(".")[0] in _IGNORED_BLUEPRINTS and "." in endpoint


def openapi_path(rule: str) -> str:
    """A Flask rule as an OpenAPI path: ``<int:id>`` becomes ``{id}``."""
    return _RULE_ARGUMENT.sub(lambda m: "{" + m.group("name") + "}", rule)


def path_parameters(rule: str) -> list[dict]:
    """The rule's arguments as OpenAPI path parameters, typed from their
    converters."""
    return [
        {
            "name": match.group("name"),
            "in": "path",
            "required": True,
            "schema": dict(
                _CONVERTERS.get(match.group("converter"), {"type": "string"})
            ),
        }
        for match in _RULE_ARGUMENT.finditer(rule)
    ]


# ── One operation ────────────────────────────────────────────────────────


def operation_for(rule, method: str, view, under_paths: bool, components: dict):
    """The operation ``method`` of ``rule`` answers, or None when it is not
    documented: the view says ``openapi = False``, or it declares nothing
    and the rule is not under APIDOCS_PATHS."""
    declared = declared_operation(rule, method, view, components)
    if declared is False:
        return None
    if declared is None and not under_paths:
        return None
    summary, _ = docstring_parts(view)
    operation = {
        "operationId": _operation_id(rule, method),
        "tags": [rule.endpoint.partition(".")[0]] if "." in rule.endpoint else [],
    }
    if summary:
        operation["summary"] = summary
    operation.update(declared or {})
    operation["parameters"] = _merge_path_parameters(
        rule.rule, operation.get("parameters", [])
    )
    if not operation["parameters"]:
        del operation["parameters"]
    if not operation.get("tags"):
        operation.pop("tags", None)
    operation.setdefault("responses", {"200": {"description": "OK"}})
    return operation


def _operation_id(rule, method: str) -> str:
    methods = [m for m in (rule.methods or ()) if m.lower() in _METHODS]
    if len(methods) > 1:
        return f"{rule.endpoint}.{method}"
    return rule.endpoint


def _merge_path_parameters(rule: str, declared: list) -> list:
    """The declared parameters, with every path argument of the rule among
    them, required and typed even when the declaration left it out."""
    by_name = {
        p.get("name"): p
        for p in declared
        if isinstance(p, dict) and p.get("in") == "path"
    }
    merged = []
    for parameter in path_parameters(rule):
        given = by_name.pop(parameter["name"], None)
        if given is None:
            merged.append(parameter)
            continue
        given = dict(given)
        given["required"] = True
        given.setdefault("schema", parameter["schema"])
        merged.append(given)
    # A declared path parameter the rule does not have describes nothing.
    merged.extend(
        p for p in declared if not (isinstance(p, dict) and p.get("in") == "path")
    )
    return merged


def declared_operation(rule, method: str, view, components: dict):
    """What the view declares for ``method``: an OpenAPI 3.1 operation, False
    to keep it out, or None when it declares nothing."""
    attribute = getattr(view, "openapi", None)
    if attribute is False:
        return False
    if isinstance(attribute, dict):
        if any(key in _METHODS for key in attribute):
            attribute = attribute.get(method)
            if attribute is False:
                return False
        if isinstance(attribute, dict):
            return _normalise_operation(attribute)
    block = docstring_block(view, rule.endpoint)
    if block is not None:
        return from_swagger2(block, components)
    from splent_io.splent_feature_apidocs.known_operations import known_operation

    known = known_operation(rule.endpoint, method)
    return _normalise_operation(known) if known is not None else None


def docstring_parts(view) -> tuple[str, str | None]:
    """The first line of the view's docstring, and the block after ``---``
    (None when it has none)."""
    doc = inspect.getdoc(view) or ""
    text, separator, block = doc.partition("\n---")
    summary = text.strip().splitlines()[0].strip() if text.strip() else ""
    return summary, (block if separator else None)


def docstring_block(view, endpoint: str = "") -> dict | None:
    """The Swagger 2.0 operation in the view's docstring, or None when it
    has none or it cannot be read. One that cannot be read is logged: the
    rest of the API is documented all the same."""
    _, block = docstring_parts(view)
    if block is None:
        return None
    try:
        parsed = yaml.safe_load(block)
    except yaml.YAMLError as error:
        logger.warning(
            "apidocs: the OpenAPI block in the docstring of %s is not valid "
            "YAML, so it is documented from its route alone: %s",
            endpoint or getattr(view, "__name__", view),
            " ".join(str(error).split()),
        )
        return None
    if not isinstance(parsed, dict):
        if parsed is not None:
            logger.warning(
                "apidocs: the OpenAPI block in the docstring of %s is not a "
                "mapping, so it is documented from its route alone",
                endpoint or getattr(view, "__name__", view),
            )
        return None
    return parsed


# ── Swagger 2.0, as the docstrings declare it, to OpenAPI 3.1 ────────────


def from_swagger2(block: dict, components: dict) -> dict:
    """A Swagger 2.0 operation as OpenAPI 3.1. What is OpenAPI 3 already in
    it (a parameter with a schema, a requestBody, a response with content)
    is kept as it is."""
    block = copy.deepcopy(block)
    for name, schema in (block.pop("definitions", None) or {}).items():
        components.setdefault("schemas", {})[name] = _schema(schema)
    consumes = list(block.pop("consumes", None) or [])
    produces = list(block.pop("produces", None) or ["application/json"])

    operation = {
        key: block[key]
        for key in (
            "tags",
            "summary",
            "description",
            "operationId",
            "deprecated",
            "security",
            "externalDocs",
        )
        if key in block
    }
    parameters, body, form = [], None, []
    for parameter in block.get("parameters") or []:
        if not isinstance(parameter, dict):
            continue
        where = parameter.get("in")
        if where == "body":
            body = parameter
        elif where == "formData":
            form.append(parameter)
        else:
            parameters.append(_parameter(parameter))
    if parameters:
        operation["parameters"] = parameters
    if "requestBody" in block:
        operation["requestBody"] = _normalise_content_holder(block["requestBody"])
    elif body is not None:
        operation["requestBody"] = _body(body, consumes)
    elif form:
        operation["requestBody"] = _form(form, consumes)

    responses = {}
    for code, response in (block.get("responses") or {}).items():
        responses[str(code)] = _response(response, produces)
    if responses:
        operation["responses"] = responses
    return operation


def _parameter(parameter: dict) -> dict:
    converted = {key: parameter[key] for key in _PARAMETER_KEYS if key in parameter}
    if "schema" in parameter:
        converted["schema"] = _schema(parameter["schema"])
    else:
        schema = {key: parameter[key] for key in _SCHEMA_KEYS if key in parameter}
        converted["schema"] = _schema(schema) if schema else {"type": "string"}
    if converted.get("in") == "path":
        converted["required"] = True
    return converted


def _body(parameter: dict, consumes: list) -> dict:
    schema = _schema(parameter.get("schema") or {})
    body = {
        "content": {
            content_type: {"schema": copy.deepcopy(schema)}
            for content_type in consumes or ["application/json"]
        }
    }
    if parameter.get("description"):
        body["description"] = parameter["description"]
    if parameter.get("required"):
        body["required"] = True
    return body


def _form(parameters: list, consumes: list) -> dict:
    properties, required = {}, []
    for parameter in parameters:
        name = parameter.get("name")
        if not name:
            continue
        schema = {key: parameter[key] for key in _SCHEMA_KEYS if key in parameter}
        schema = _schema(schema) if schema else {"type": "string"}
        if parameter.get("description"):
            schema["description"] = parameter["description"]
        properties[name] = schema
        if parameter.get("required"):
            required.append(name)
    has_file = any(p.get("format") == "binary" for p in properties.values())
    content_types = [ct for ct in consumes if ct in _FORM_TYPES or ct.endswith("json")]
    if not any(ct in _FORM_TYPES for ct in content_types):
        content_types.insert(
            0,
            "multipart/form-data" if has_file else "application/x-www-form-urlencoded",
        )
    content = {}
    for content_type in content_types:
        fields = properties
        if content_type.endswith("json"):
            # A file is a form's; a JSON body carries the rest.
            fields = {
                name: schema
                for name, schema in properties.items()
                if schema.get("format") != "binary"
            }
        schema = {"type": "object", "properties": copy.deepcopy(fields)}
        needed = [name for name in required if name in fields]
        if needed:
            schema["required"] = needed
        content[content_type] = {"schema": schema}
    return {"content": content, **({"required": True} if required else {})}


def _response(response, produces: list) -> dict:
    if not isinstance(response, dict):
        return {"description": str(response or "")}
    converted = {"description": str(response.get("description") or "")}
    if "content" in response:
        converted["content"] = _normalise_content(response["content"])
    elif "schema" in response or "examples" in response:
        schema = _schema(response["schema"]) if "schema" in response else None
        examples = response.get("examples") or {}
        content = {}
        for content_type in produces:
            media = {}
            if schema is not None:
                media["schema"] = copy.deepcopy(schema)
            if content_type in examples:
                media["example"] = examples[content_type]
            content[content_type] = media
        converted["content"] = content
    if "headers" in response:
        converted["headers"] = {
            name: _header(header) for name, header in response["headers"].items()
        }
    return converted


def _header(header) -> dict:
    if not isinstance(header, dict):
        return {"schema": {"type": "string"}}
    converted = (
        {"description": header["description"]} if "description" in header else {}
    )
    if "schema" in header:
        converted["schema"] = _schema(header["schema"])
    else:
        schema = {key: header[key] for key in _SCHEMA_KEYS if key in header}
        converted["schema"] = _schema(schema) if schema else {"type": "string"}
    return converted


def _schema(schema):
    """A schema as OpenAPI 3.1 reads it: references into components,
    ``nullable`` as a type that admits null, a file as binary."""
    if isinstance(schema, list):
        return [_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    converted = {}
    for key, value in schema.items():
        if key == "$ref" and isinstance(value, str):
            converted[key] = value.replace("#/definitions/", "#/components/schemas/")
        elif key in ("properties", "patternProperties", "definitions", "$defs"):
            converted[key] = {
                name: _schema(item) for name, item in (value or {}).items()
            }
        elif key in ("x-nullable", "nullable"):
            continue
        else:
            converted[key] = _schema(value)
    if converted.get("type") == "file":
        converted["type"] = "string"
        converted["format"] = "binary"
    if schema.get("nullable") is True or schema.get("x-nullable") is True:
        kind = converted.get("type")
        if isinstance(kind, str):
            converted["type"] = [kind, "null"]
    return converted


def _normalise_content(content) -> dict:
    if not isinstance(content, dict):
        return {}
    normalised = {}
    for content_type, media in content.items():
        media = dict(media or {})
        if "schema" in media:
            media["schema"] = _schema(media["schema"])
        normalised[content_type] = media
    return normalised


def _normalise_content_holder(holder) -> dict:
    holder = dict(holder or {})
    if "content" in holder:
        holder["content"] = _normalise_content(holder["content"])
    return holder


def _normalise_operation(operation: dict) -> dict:
    """An OpenAPI 3 operation declared as data, its schemas as 3.1 reads
    them, copied so the declaration is never changed."""
    operation = copy.deepcopy(operation)
    for parameter in operation.get("parameters") or []:
        if isinstance(parameter, dict) and "schema" in parameter:
            parameter["schema"] = _schema(parameter["schema"])
    if "requestBody" in operation:
        operation["requestBody"] = _normalise_content_holder(operation["requestBody"])
    for code, response in list((operation.get("responses") or {}).items()):
        if isinstance(response, dict):
            response = dict(response)
            if "content" in response:
                response["content"] = _normalise_content(response["content"])
            operation["responses"][code] = response
    if "responses" in operation:
        operation["responses"] = {
            str(code): response for code, response in operation["responses"].items()
        }
    return operation


# ── Tokens ───────────────────────────────────────────────────────────────


def _apply_security(operation: dict, schemes: dict) -> None:
    """Point an operation's requirements at the schemes the product has.

    TOKEN_SCHEME stands for any of them. Without apikeys the product takes
    no token at all, so a requirement would describe nothing.
    """
    requirements = operation.get("security")
    if requirements is None:
        return
    if not schemes:
        operation.pop("security")
        return
    resolved = []
    for requirement in requirements or []:
        if not isinstance(requirement, dict):
            continue
        if TOKEN_SCHEME in requirement or BEARER_SCHEME in requirement:
            scopes = requirement.get(TOKEN_SCHEME, requirement.get(BEARER_SCHEME))
            resolved.extend({name: list(scopes or [])} for name in schemes)
        elif all(name in schemes for name in requirement):
            resolved.append(requirement)
    if requirements and not resolved:
        operation.pop("security")
        return
    operation["security"] = resolved
