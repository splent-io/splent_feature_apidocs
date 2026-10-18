from flask import render_template
from splent_framework.hooks.template_hooks import register_template_hook


def developer_link():
    return render_template("hooks/sidebar_apidocs.html")


# The Developer section belongs to apikeys_uvlhub, which keeps this slot for
# the link uvlhub put first in it.
register_template_hook("apikeys.sidebar.developer", developer_link)
