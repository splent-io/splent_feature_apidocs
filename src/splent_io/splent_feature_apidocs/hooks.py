"""Template hooks for splent_feature_apidocs.

The link to the docs goes in apikeys' developer slot, right after the API
tokens entry of the signed-in sidebar, since the docs are read by the same
people who create the tokens. Without apikeys nothing fills that slot and
/apidocs is still served; the product links it wherever it likes.
"""

from flask import render_template
from splent_framework.hooks.template_hooks import register_template_hook


def developer_link():
    return render_template("hooks/sidebar_apidocs.html")


register_template_hook("apikeys.sidebar.developer", developer_link, order=10)
