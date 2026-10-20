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


def inject_config(app):
    app.config.update(
        {
            # Title of the Swagger UI page and of the spec's info block.
            "APIDOCS_TITLE": os.getenv("APIDOCS_TITLE", DEFAULT_TITLE),
            # Shown under the title. Empty leaves the spec without one.
            "APIDOCS_DESCRIPTION": os.getenv("APIDOCS_DESCRIPTION", ""),
            # The version of the API the docs describe (info.version).
            "APIDOCS_VERSION": os.getenv("APIDOCS_VERSION", "1.0.0"),
        }
    )
