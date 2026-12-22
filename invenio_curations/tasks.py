# -*- coding: utf-8 -*-
#
# This file is part of Invenio.
# Copyright (C) 2024-2025 Graz University of Technology.
#
# Invenio-Curations is free software; you can redistribute it and/or modify it
# under the terms of the MIT License; see LICENSE file for more details.

"""Celery tasks for curations."""

from celery import shared_task
from flask import current_app
from invenio_access.permissions import system_identity
from invenio_rdm_records.records.api import RDMDraft
from invenio_requests.proxies import current_events_service as events_service
from invenio_requests.proxies import current_requests_service as requests_service

from .proxies import current_curations_service, unproxy
from .services import CurationRequestService
from .services.errors import OpenRecordCurationRequestAlreadyExistsError
from .services.events import CurationCommentEventType
from .services.utils import auto_accept_enabled, auto_remarks, curations_enabled


@shared_task(ignore_result=True)
def request_record_curation(topic: RDMDraft, user_id: str) -> None:
    """Creates a task to request moderation for a RDM record."""
    _curations_service: CurationRequestService = unproxy(current_curations_service)
    try:
        _curations_service.create(system_identity, topic=topic, user_id=user_id)
    except OpenRecordCurationRequestAlreadyExistsError as ex:
        # Request already exists. Just log the warning.
        current_app.logger.warning(ex.description)


@shared_task(ignore_result=True)
def auto_review_curation_request(request_id: str) -> None:
    """Automatically review (and optionally accept) a curation request.

    Performs the following, if the request is still in a reviewable state and
    the ``CURATIONS_ENABLED`` config is active:

    1. If ``CURATIONS_AUTO_ACCEPT_CURATION_REQUESTS`` resolves to true, the
       system performs the ``review`` action.
    2. If ``CURATIONS_AUTO_REMARKS_GENERATOR`` is configured, its remarks are
       added as a comment to the request.
    3. If auto-accept is enabled, the ``accept`` action is performed.

    The actual config-dependent behavior is resolved via the helper functions
    from :mod:`invenio_curations.services.utils`.
    """
    if not curations_enabled():
        return

    request = requests_service.read(id_=request_id, identity=system_identity)._obj
    if request.status not in ["submitted", "resubmitted"]:
        return

    auto_accept = auto_accept_enabled(request)
    if auto_accept:
        requests_service.execute_action(
            identity=system_identity,
            id_=request_id,
            action="review",
        )

    remarks = auto_remarks(request)
    if remarks:
        events_service.create(
            identity=system_identity,
            request_id=request_id,
            event_type=CurationCommentEventType(),
            data={
                "payload": {
                    "content": "\n".join(f"<p>{remark}</p>" for remark in remarks),
                    "format": "html",
                }
            },
        )

    if auto_accept:
        requests_service.execute_action(
            identity=system_identity,
            id_=request_id,
            action="accept",
            data={
                "payload": {
                    "content": "<p>Automatically accepted by the system</p>",
                    "format": "html",
                }
            },
        )
