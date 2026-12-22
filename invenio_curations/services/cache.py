# -*- coding: utf-8 -*-
#
# This file is part of Invenio.
# Copyright (C) 2026 Graz University of Technology.
#
# Invenio-Curations is free software; you can redistribute it and/or modify it
# under the terms of the MIT License; see LICENSE file for more details.

"""Request-scoped cache for the curation request lookup.

Caching the curation request for a record (see
:meth:`invenio_curations.services.service.CurationRequestService._get_topic_request`)
avoids running an :class:`~invenio_records_resources.services.SearchService` query
on every permission check, which can happen several times per record in a single
request. The cache is scoped to the current request/context via ``flask.g``.

Because the request lookup is cached, it must be invalidated whenever a curation
request transitions (create, accept, review, delete, ...). All these mutation
points live within ``invenio-curations`` (the :mod:`.requests.curation` actions,
the :meth:`~invenio_curations.services.service.CurationRequestService.create`
method and the :mod:`.services.components` component), so they call
:func:`clear_curations_cache` when the state changes.
"""

from flask import g

_CACHE_KEY = "curations_topic_request_cache"


def get_curations_cache() -> dict:
    """Return the request-scoped curation cache dict (created lazily)."""
    return g.setdefault(_CACHE_KEY, {})


def clear_curations_cache() -> None:
    """Clear the request-scoped curation cache.

    Call this whenever a curation request is created, updated or deleted so
    subsequent lookups in the same request/context are not served stale data.
    """
    g.pop(_CACHE_KEY, None)
