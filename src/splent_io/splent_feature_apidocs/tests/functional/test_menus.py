"""The link to the docs in the menu registry.

The link was only drawn in apikeys' developer slot, so a product without
apikeys had no link at all, and the openhubs model asked for apikeys
wherever it had apidocs. It is now an entry of its own, first in the
developer section the framework gives every product, and opens in a new
tab.
"""

import pytest
from flask_babel import force_locale
from flask_login import login_user
from splent_framework.nav import menu_registry
from splent_framework.nav.menu_registry import get_menu_items, menu_sections


class _Account:
    """A signed-in, active account with no role of note. It has an id, as
    the features that hear every sign-in (audit) read one."""

    id = 1
    is_authenticated = True
    is_anonymous = False
    is_active = True
    active = True
    role = "user"

    def get_id(self):
        return "1"


@pytest.fixture
def only_apidocs(test_app, monkeypatch, no_access_policies):
    """The sidebar of a product with apidocs and nothing else: no apikeys
    entry, no token service, none of the product's hide or order."""
    items = {
        key: item for key, item in menu_registry._items.items() if key == "apidocs"
    }
    monkeypatch.setattr(menu_registry, "_items", items)
    monkeypatch.delitem(test_app.splent_services, "ApiTokenService", raising=False)
    monkeypatch.setitem(test_app.config, menu_registry.LAYOUT_MENU_CONFIG, {})


def _sections(test_app, account=None):
    with test_app.test_request_context("/"):
        if account is not None:
            if not hasattr(test_app, "login_manager"):
                pytest.skip("this product has no accounts to sign in with")
            login_user(account, force=True)
        return {section["key"]: section for section in menu_sections()}


def test_the_link_is_registered_to_open_in_a_new_tab(test_app):
    items = {item.key: item for item in get_menu_items()}

    apidocs = items["apidocs"]
    with test_app.test_request_context("/"), force_locale("en"):
        assert str(apidocs.label) == "API docs"
    assert apidocs.section == "developer"
    assert apidocs.order == 10
    assert apidocs.endpoint == "flasgger.apidocs"
    assert apidocs.icon == "book-open"
    assert apidocs.external is True


def test_a_signed_in_account_sees_it_without_apikeys(test_app, only_apidocs):
    sections = _sections(test_app, _Account())

    [entry] = sections["developer"]["entries"]
    assert entry["key"] == "apidocs"
    assert entry["url"] == "/apidocs/"
    assert entry["external"] is True


def test_a_visitor_does_not(test_app, only_apidocs):
    assert "developer" not in _sections(test_app)
