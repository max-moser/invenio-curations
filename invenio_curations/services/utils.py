# -*- coding: utf-8 -*-
#
# Copyright (C) 2025-2026 Graz University of Technology.
#
# Invenio-Curations is free software; you can redistribute it and/or
# modify it under the terms of the MIT License; see LICENSE file for more
# details.

"""Utils module."""

from collections.abc import Callable
from typing import Any

import nh3
from flask import current_app
from flask_principal import Identity
from invenio_accounts.models import User
from invenio_db import db


class HTMLParseError(Exception):
    """Custom HTML parsing exception."""


def curations_enabled() -> bool:
    """Return whether the curations module is enabled."""
    return bool(current_app.config.get("CURATIONS_ENABLED", True))


def auto_accept_enabled(request: Any) -> bool:
    """Return whether the given curation request should be auto-accepted.

    The ``CURATIONS_AUTO_ACCEPT_CURATION_REQUESTS`` config can either be a plain
    boolean or a callable accepting the request and returning a boolean.
    """
    conf = current_app.config.get("CURATIONS_AUTO_ACCEPT_CURATION_REQUESTS", False)
    if callable(conf):
        return bool(conf(request))
    return bool(conf)


def auto_remarks(request: Any) -> list[str]:
    """Generate automatic remarks for the given curation request.

    The ``CURATIONS_AUTO_REMARKS_GENERATOR`` config is a callable accepting the
    request and returning a list of remark strings. Returns an empty list when
    not configured.
    """
    generator: Callable[[Any], list[str]] | None = current_app.config.get(
        "CURATIONS_AUTO_REMARKS_GENERATOR"
    )
    if generator is None:
        return []
    return list(generator(request))


def auto_review_configured() -> bool:
    """Return whether the auto-review task should be scheduled.

    Only schedules work when curations are enabled and at least one of the
    auto-accept or auto-remarks configs is active.
    """
    if not curations_enabled():
        return False
    acc = current_app.config.get("CURATIONS_AUTO_ACCEPT_CURATION_REQUESTS", False)
    return bool(acc) or (
        current_app.config.get("CURATIONS_AUTO_REMARKS_GENERATOR") is not None
    )


def cleanup_html_tags(text: str) -> str:
    """Strip given text of HTML tags using nh3 library."""
    if not nh3.is_html(text):
        return text
    try:
        return nh3.clean(text, tags=set(), attributes={})
    except Exception as e:
        msg = "Could not parse html input"
        raise HTMLParseError(msg) from e


def is_identity_privileged(privileged_roles: list[str], identity: Identity) -> bool:
    """Check if given identity is privileged in curation context."""
    user = db.session.get(User, identity.id)

    if user:
        return any(role in privileged_roles for role in user.roles)

    return False


def delete_field_from_dict(data: dict, field_path: str) -> None:
    """Remove the field (in dotted-path notation) from the given dict."""
    parts = field_path.split(".")
    node = data

    # Iterate over the path in the dictionary; exit early if the path can't be followed
    # or we hit something other than a nested dictionary before the leaf
    for part in parts[:-1]:
        if not isinstance(node, dict):
            return
        elif part not in node:
            return

        node = node[part]

    # Remove the field
    *_, field_name = parts
    if isinstance(node, dict) and field_name in node:
        node.pop(field_name, None)
