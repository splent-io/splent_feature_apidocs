"""What apidocs knows of the API of a feature that declares nothing yet.

apikeys' token API is what every client calls first, and its views carry
no spec block: their docstrings are notes on the throttle for whoever reads
the code. Until apikeys declares its operations (an ``openapi`` attribute on
each view, see openapi.py), they are described here, by endpoint, as OpenAPI
3.1 data. A declaration of the view's own always wins over these, so the
day apikeys ships its own this file has nothing left to say for it.
"""

import copy

#: The shape every refusal of apikeys answers with.
_ERROR = {
    "type": "object",
    "required": ["error", "code"],
    "properties": {
        "error": {"type": "string", "description": "What went wrong, for a person"},
        "code": {"type": "string", "description": "What went wrong, for a program"},
    },
}

#: A token as the API describes it. It never carries the token itself.
_TOKEN = {
    "type": "object",
    "properties": {
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "prefix": {
            "type": "string",
            "description": "The first characters, to tell tokens apart",
        },
        "scopes": {"type": "array", "items": {"type": "string"}},
        "created_at": {"type": "string", "format": "date-time"},
        "expires_at": {"type": ["string", "null"], "format": "date-time"},
        "last_used_at": {"type": ["string", "null"], "format": "date-time"},
        "revoked_at": {"type": ["string", "null"], "format": "date-time"},
        "revoked_reason": {"type": ["string", "null"]},
    },
}


def _refusal(description: str) -> dict:
    return {
        "description": description,
        "content": {"application/json": {"schema": _ERROR}},
    }


_TOKENS = "Tokens"

OPERATIONS = {
    ("apikeys.api_create_token", "post"): {
        "tags": [_TOKENS],
        "summary": "Exchange an email and a password for a token, shown once",
        "description": (
            "The only endpoint that reads a password, and the only one "
            "throttled per address and per account. Every other call of the "
            "API sends the token it answers with. The token is in this answer "
            "and nowhere else: keep it."
        ),
        "security": [],
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["email", "password"],
                        "properties": {
                            "email": {"type": "string", "maxLength": 254},
                            "password": {"type": "string"},
                            "name": {
                                "type": "string",
                                "description": "A label for the token. splent CLI when left out",
                            },
                            "scopes": {
                                "oneOf": [
                                    {"type": "array", "items": {"type": "string"}},
                                    {
                                        "type": "string",
                                        "description": "Comma separated",
                                    },
                                ],
                                "description": "The product's default scopes when left out",
                            },
                            "ttl_days": {
                                "type": ["integer", "null"],
                                "description": (
                                    "Days the token lasts. Left out: the product's "
                                    "default; null: no expiry, where the product "
                                    "issues such tokens"
                                ),
                            },
                        },
                    }
                }
            },
        },
        "responses": {
            "201": {
                "description": "The token, in token, and what it may do",
                "content": {
                    "application/json": {
                        "schema": {
                            "allOf": [
                                _TOKEN,
                                {
                                    "type": "object",
                                    "properties": {"token": {"type": "string"}},
                                },
                            ]
                        }
                    }
                },
            },
            "400": _refusal("The body is not a JSON object, or a field is not valid"),
            "401": _refusal("Invalid email or password"),
            "403": _refusal(
                "The account is not active, or it has to confirm its address "
                "before a token that writes (code email_unconfirmed)"
            ),
            "409": _refusal("The account holds as many tokens as it may"),
            "413": _refusal("The body is larger than the limit"),
            "429": _refusal(
                "Too many failed attempts; Retry-After says when to come back"
            ),
        },
    },
    ("apikeys.api_whoami", "get"): {
        "tags": [_TOKENS],
        "summary": "Who the token belongs to, and what it may do",
        "security": [{"ApiKeyAuth": []}],
        "responses": {
            "200": {
                "description": "The account and the token",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "user": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type": "integer"},
                                        "email": {"type": "string"},
                                    },
                                },
                                "token": _TOKEN,
                            },
                        }
                    }
                },
            },
            "401": _refusal("No token, or one that is unknown, revoked or expired"),
        },
    },
    ("apikeys.api_revoke_current_token", "delete"): {
        "tags": [_TOKENS],
        "summary": "Revoke the token being sent: signing out, for a program",
        "security": [{"ApiKeyAuth": []}],
        "responses": {
            "200": {
                "description": "Whether it was revoked, and which",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "revoked": {"type": "boolean"},
                                "prefix": {"type": "string"},
                            },
                        }
                    }
                },
            },
            "401": _refusal("No token, or one that is unknown, revoked or expired"),
        },
    },
}


def known_operation(endpoint: str, method: str) -> dict | None:
    """What apidocs knows of ``method`` on ``endpoint``, a copy, or None."""
    operation = OPERATIONS.get((endpoint, method))
    return copy.deepcopy(operation) if operation is not None else None
