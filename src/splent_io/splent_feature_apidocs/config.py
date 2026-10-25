"""
apidocs feature configuration.

Injects environment variables into Flask app.config.
Every value has a working default, so the feature needs no .env entry to run.

To regenerate from source code: splent feature:inject-config splent_feature_apidocs
"""

import os

#: The title when the product sets none. {SITE_NAME} is replaced when the
#: docs are served, since the site name may come from a feature that loads
#: after this one.
DEFAULT_TITLE = "{SITE_NAME} REST API"

#: The prefixes of the rules documented even when their views declare
#: nothing.
DEFAULT_PATHS = ["/api/"]


def _list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None:
        return list(default)
    return [part.strip() for part in raw.split(",") if part.strip()]


def inject_config(app):
    app.config.update(
        {
            # Title of the Swagger UI page and of the spec's info block.
            "APIDOCS_TITLE": os.getenv("APIDOCS_TITLE", DEFAULT_TITLE),
            # Shown under the title. Empty leaves the spec without one.
            "APIDOCS_DESCRIPTION": os.getenv("APIDOCS_DESCRIPTION", ""),
            # The version of the API the docs describe (info.version).
            "APIDOCS_VERSION": os.getenv("APIDOCS_VERSION", "1.0.0"),
            # The paths that are the API: every rule under them is
            # documented, from its route when its view declares nothing.
            "APIDOCS_PATHS": _list("APIDOCS_PATHS", DEFAULT_PATHS),
        }
    )
