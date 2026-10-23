# splent_feature_apidocs

Documentation for a SPLENT product's REST API. It serves a Swagger UI at
`/apidocs/` and the spec behind it at `/apispec_1.json`, both built by
[flasgger](https://github.com/flasgger/flasgger) from the OpenAPI blocks in
the docstrings of the product's views.

The feature documents no route of its own. Every feature that has an API
documents it where the code is, and this one says what the API as a whole
is: its title, description and version, and how it takes a token.

## Documenting a route

Write the OpenAPI block in the view's docstring, after a `---` line. An
operation that needs an API token names the `ApiKeyAuth` scheme:

```python
@reports_bp.route("/api/v1/reports", methods=["GET"])
@require_token("read_reports")
def api_list_reports():
    """
    List the published reports
    ---
    tags:
      - Reports
    security:
      - ApiKeyAuth: []
    responses:
      200:
        description: The reports, newest first
    """
```

The route then appears in the docs the next time they are served.

## Tokens

When the product installs `splent_feature_apikeys`, the spec describes how
that feature reads a token:

| Scheme              | Header          | Value               |
|---------------------|-----------------|---------------------|
| `ApiKeyAuth`        | `Authorization` | `Bearer <token>`    |
| one per alias       | the alias       | the token as it is  |

The aliases are the headers the product lists in apikeys'
`APIKEYS_HEADER_ALIASES`, and each scheme is named after its header
(`X-API-Key`, say). Any one scheme is enough, which is what the spec's
global `security` says. Without apikeys the spec describes no token at all.
An apikeys release that predates header aliases reads the Bearer header
alone, and then the spec describes `ApiKeyAuth` only.

## Settings

| Variable              | Default                 | Meaning                                  |
|-----------------------|-------------------------|------------------------------------------|
| `APIDOCS_TITLE`       | `{SITE_NAME} REST API`  | Title of the page and of the spec        |
| `APIDOCS_DESCRIPTION` | empty                   | Shown under the title, left out if empty |
| `APIDOCS_VERSION`     | `1.0.0`                 | The spec's `info.version`                |

`{SITE_NAME}` in the title or the description becomes the product's
`SITE_NAME` when the docs are served. A product without one gets the title
`REST API`. They are read when the docs are served rather than when the
feature loads, so a site name or a token header that another feature
configures later in the startup is always found.

```toml
# The product's pyproject.toml
[tool.splent.config]
APIDOCS_TITLE = "Reports API (v2)"
APIDOCS_DESCRIPTION = "The reports and the files they cite."
APIDOCS_VERSION = "2.0.0"
```

## The sidebar link

"API docs" is an entry of the framework's menu registry.

| Key | Section | Order | Icon | Opens | Shown to |
|-----|---------|-------|------|-------|----------|
| `apidocs` | `developer` | 10 | `book-open` | `/apidocs/`, in a new tab | Signed-in accounts |

It does not depend on apikeys: the developer section is one the framework
gives every product, so a product without apikeys still shows the link.
With apikeys its token entries come after it in the same section. The
entry is `external`, so the shell draws it with `target="_blank"` and
`rel="noopener"`. A product hides or reorders it by key in its
`[tool.splent.layout.menu]`.

For one minor the link is also added to `apikeys.sidebar.developer`, the
slot apikeys opens beside its API tokens entry, for the shells that fill
their sidebar from hooks, with the label it had there, "Read the API
docs". That markup is in
`templates/hooks/sidebar_apidocs.html`, which a product can override with
its own layout's, and without apikeys the slot does not exist. A shell
draws the registry or those slots, never both, or the link shows twice.

## Use it in a product

```bash
splent feature:add splent_feature_apidocs
```

It needs no `.env` entry and no migration.

## Develop

```bash
splent feature:test splent_feature_apidocs
splent feature:contract splent_feature_apidocs
```
