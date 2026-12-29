"""
Implements the client that interacts with Customer.io's App API using app keys.
"""

import base64
import json
from urllib.parse import quote, urlencode

from .client_base import ClientBase, CustomerIOException
from .regions import Region, Regions


def _payload_from_fields(source, field_map):
    return {
        name: value
        for field, name in field_map.items()
        if (value := getattr(source, field, None)) is not None
    }


def _path_segment(name, value):
    """Return ``value`` escaped for use as one URL path segment.

    Raises :class:`CustomerIOException` when ``value`` is ``None`` or empty.
    """
    if value is None or value == "":
        raise CustomerIOException(f"{name} is required")
    return quote(str(value), safe="")


def _query_string(params):
    """Build a ``?key=value`` query string, skipping ``None`` values.

    Booleans are sent as ``true`` or ``false``.
    """
    query = {
        key: (str(value).lower() if isinstance(value, bool) else value)
        for key, value in params.items()
        if value is not None
    }
    return f"?{urlencode(query)}" if query else ""


# What the API answers when a send leaves out one of these fields.
_MISSING_SEND_FIELD_MESSAGES = {
    "transactional_message_id": 'Missing required field: "transactional_message_id"',
    "identifiers": 'Missing required field: "identifiers".',
}


def _require_send_fields(request, fields):
    """Check a send ``request`` dict has each of ``fields``, in order.

    Raises :class:`CustomerIOException` with the API's own message for the first
    field that is missing or ``None``, which the API refuses with a 400. Anything
    other than a dict is sent as before.
    """
    if isinstance(request, dict):
        for field in fields:
            if request.get(field) is None:
                raise CustomerIOException(_MISSING_SEND_FIELD_MESSAGES[field])


# What the API answers for a collection source with no credentials, by provider.
# With any other provider it answers this for the provider instead.
_SOURCE_PROVIDER_MESSAGE = "provider must be s3, gcs or azure"
_SOURCE_CREDENTIALS_MESSAGES = {
    "s3": "an s3 source needs access_key_id and secret_access_key",
    "gcs": "a gcs source needs service_account_key",
    "azure": "sas_url must be an https URL on blob.core.windows.net",
}


def _snippet_body(name, value):
    """Return the ``{"name": ..., "value": ...}`` body for a snippet create or update.

    Raises :class:`CustomerIOException` when either is not a non-empty string.
    """
    for field, given in (("name", name), ("value", value)):
        if not isinstance(given, str) or given == "":
            raise CustomerIOException(f"{field} is required")
    return {"name": name, "value": value}


def _json_lines(content):
    """Parse a JSON Lines body, one JSON value per line, into a list.

    Blank lines and ``null`` values are skipped, so an empty body or ``null`` gives
    ``[]``.
    """
    rows = []
    for line in content.splitlines():
        if line.strip():
            row = json.loads(line)
            if row is not None:
                rows.append(row)
    return rows


_ASSET_CONTENT_TYPES = {
    "bmp": "image/bmp",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "pdf": "application/pdf",
}


def _asset_content_type(filename):
    """Return the accepted asset MIME type for ``filename``'s extension, or ``None``."""
    _, dot, extension = filename.rpartition(".")
    return _ASSET_CONTENT_TYPES.get(extension.lower()) if dot else None


COMMON_MESSAGE_FIELD_MAP = {
    "transactional_message_id": "transactional_message_id",
    "identifiers": "identifiers",
    "disable_message_retention": "disable_message_retention",
    "queue_draft": "queue_draft",
    "message_data": "message_data",
    "send_at": "send_at",
    "language": "language",
}

EMAIL_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    # from is a reserved keyword, so the object field is `_from`.
    "_from": "from",
    "to": "to",
    "headers": "headers",
    "reply_to": "reply_to",
    "cc": "cc",
    "bcc": "bcc",
    "subject": "subject",
    "preheader": "preheader",
    "body": "body",
    "body_plain": "body_plain",
    "body_amp": "body_amp",
    "fake_bcc": "fake_bcc",
    "send_to_unsubscribed": "send_to_unsubscribed",
    "tracked": "tracked",
    "attachments": "attachments",
    "disable_css_preprocessing": "disable_css_preprocessing",
    "auto_create": "auto_create",
}

PUSH_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    "to": "to",
    "send_to_unsubscribed": "send_to_unsubscribed",
    "title": "title",
    "message": "message",
    "image_url": "image_url",
    "link": "link",
    "custom_data": "custom_data",
    "custom_payload": "custom_payload",
    "device": "custom_device",
    "sound": "sound",
    "auto_create": "auto_create",
}

SMS_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    # from is a reserved keyword, so the object field is `_from`.
    "_from": "from",
    "to": "to",
    "send_to_unsubscribed": "send_to_unsubscribed",
    "tracked": "tracked",
    "auto_create": "auto_create",
}

WHATSAPP_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    "to": "to",
    "send_to_unsubscribed": "send_to_unsubscribed",
    "tracked": "tracked",
}

INBOX_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    "to": "to",
    "auto_create": "auto_create",
}

IN_APP_FIELD_MAP = COMMON_MESSAGE_FIELD_MAP | {
    "auto_create": "auto_create",
}

# The ways to give a broadcast trigger its audience; a request may use one at most.
TRIGGER_BROADCAST_AUDIENCE_FIELDS = (
    "recipients",
    "ids",
    "emails",
    "phones",
    "per_user_data",
    "data_file_url",
)

TRIGGER_BROADCAST_FIELD_MAP = {
    field: field
    for field in TRIGGER_BROADCAST_AUDIENCE_FIELDS
    + (
        "data",
        "id_ignore_missing",
        "email_ignore_missing",
        "email_add_duplicates",
        "phone_ignore_missing",
        "phone_add_duplicates",
        "scheduled_at",
        "expires_after",
        "rate_limit",
        "filter",
    )
}

# The ways to give a repeatable send trigger its audience; a request may use one at most.
TRIGGER_NEWSLETTER_AUDIENCE_FIELDS = (
    "recipients",
    "ids",
    "emails",
    "phones",
    "per_user_data",
    "data_file_url",
)

TRIGGER_NEWSLETTER_FIELD_MAP = {
    field: field
    for field in TRIGGER_NEWSLETTER_AUDIENCE_FIELDS
    + (
        "data",
        "id_ignore_missing",
        "email_ignore_missing",
        "email_add_duplicates",
        "phone_ignore_missing",
        "phone_add_duplicates",
        "scheduled_at",
        "expires_after",
        "rate_limit",
        "filter",
    )
}


class APIClient(ClientBase):
    def __init__(
        self,
        key,
        url=None,
        region=Regions.US,
        retries=3,
        timeout=10,
        backoff_factor=0.02,
        use_connection_pooling=True,
    ):
        if not isinstance(region, Region):
            raise CustomerIOException("invalid region provided")

        self.key = key
        self.url = url or f"https://{region.api_host}"
        super().__init__(
            retries=retries,
            timeout=timeout,
            backoff_factor=backoff_factor,
            use_connection_pooling=use_connection_pooling,
        )

    def send_email(self, request):
        if isinstance(request, SendEmailRequest):
            request = request._to_dict()
        resp = self.send_request("POST", self.url + "/v1/send/email", request)
        return resp.json()

    def send_push(self, request):
        if isinstance(request, SendPushRequest):
            request = request._to_dict()
        _require_send_fields(request, ("transactional_message_id", "identifiers"))
        resp = self.send_request("POST", self.url + "/v1/send/push", request)
        return resp.json()

    def send_sms(self, request):
        if isinstance(request, SendSMSRequest):
            request = request._to_dict()
        _require_send_fields(request, ("transactional_message_id", "identifiers"))
        resp = self.send_request("POST", self.url + "/v1/send/sms", request)
        return resp.json()

    def send_whatsapp(self, request):
        if isinstance(request, SendWhatsAppRequest):
            request = request._to_dict()
        _require_send_fields(request, ("transactional_message_id", "identifiers"))
        resp = self.send_request("POST", self.url + "/v1/send/whatsapp", request)
        return resp.json()

    def send_inbox_message(self, request):
        if isinstance(request, SendInboxMessageRequest):
            request = request._to_dict()
        _require_send_fields(request, ("identifiers", "transactional_message_id"))
        resp = self.send_request("POST", self.url + "/v1/send/inbox_message", request)
        return resp.json()

    def send_in_app(self, request):
        if isinstance(request, SendInAppRequest):
            request = request._to_dict()
        _require_send_fields(request, ("identifiers", "transactional_message_id"))
        resp = self.send_request("POST", self.url + "/v1/send/in_app", request)
        return resp.json()

    def create_import(self, import_data):
        """Start a CSV import, such as a ``device`` import, and return the API response.

        ``import_data`` is a dict with the import settings. It needs at least
        ``data_file_url``, ``type`` and a non-empty ``name``. The API checks the other
        fields.
        """
        if not isinstance(import_data, dict):
            raise CustomerIOException("import_data must be a dict")
        for field in ("data_file_url", "type"):
            if not import_data.get(field):
                raise CustomerIOException(f"{field} is required to create an import")
        if import_data.get("name") is None or import_data.get("name") == "":
            raise CustomerIOException("name must be a non-empty string")
        resp = self.send_request("POST", self.url + "/v1/imports", {"import": import_data})
        return resp.json()

    def get_import(self, import_id):
        """Return the import with the given id, including its state and row counts."""
        if import_id is None or import_id == "":
            raise CustomerIOException("import_id is required to get an import")
        url = f"{self.url}/v1/imports/{quote(str(import_id), safe='')}"
        resp = self.send_request("GET", url)
        return resp.json()

    def list_transactional_messages(self):
        """Return the transactional messages in the workspace (``{"messages": [...]}``).

        This lists the messages you trigger, not their deliveries.
        """
        resp = self.send_request("GET", self.url + "/v1/transactional")
        return resp.json()

    def get_transactional_message(self, transactional_id):
        """Return the transactional message with the given id (``{"message": {...}}``)."""
        url = self._transactional_url(transactional_id)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_contents(self, transactional_id):
        """Return every content variant (one per language) of a transactional message.

        The response is ``{"contents": [...]}``.
        """
        url = self._transactional_url(transactional_id) + "/contents"
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_content(self, transactional_id, content_id):
        """Return one content variant of a transactional message by its id.

        The response is ``{"content": {...}}``. To look a variant up by language, use
        :meth:`get_transactional_message_language`.
        """
        content = _path_segment("content_id", content_id)
        url = f"{self._transactional_url(transactional_id)}/contents/{content}"
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_language(self, transactional_id, language):
        """Return the content variant of a transactional message for a language.

        ``language`` is a language tag such as ``"fr"``. An empty string selects the
        default language.
        """
        url = self._transactional_language_url(transactional_id, language)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_deliveries(
        self,
        transactional_id,
        start=None,
        limit=None,
        metric=None,
        start_ts=None,
        end_ts=None,
        get_tracked_responses=None,
    ):
        """Return the deliveries (individual sends) of a transactional message.

        All filters are optional. ``start`` is the ``next`` cursor from a previous page,
        ``metric`` (such as ``"delivered"``) filters the deliveries, ``start_ts`` and
        ``end_ts`` are Unix timestamps, and
        ``get_tracked_responses=True`` adds in-app survey responses to each delivery.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "metric": metric,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "get_tracked_responses": get_tracked_responses,
            }
        )
        url = self._transactional_url(transactional_id) + "/messages" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_metrics(self, transactional_id, period=None, steps=None):
        """Return delivery metrics for a transactional message over time.

        ``period`` is ``"hours"``, ``"days"``, ``"weeks"`` or ``"months"`` and ``steps`` is
        the number of periods to return. Both are optional.
        """
        query = _query_string({"period": period, "steps": steps})
        url = self._transactional_url(transactional_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_transactional_message_link_metrics(
        self, transactional_id, period=None, steps=None, unique=None
    ):
        """Return link click metrics for a transactional message over time.

        ``period`` and ``steps`` work as in :meth:`get_transactional_message_metrics`.
        ``unique=True`` counts each person once per link.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._transactional_url(transactional_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def update_transactional_message_content(self, transactional_id, content_id, content):
        """Update a content variant of a transactional message and return the result.

        ``content`` is a dict of the fields to change, such as ``body``, ``subject``,
        ``preheader_text`` or ``from_id``; only those fields change, and later sends use
        the updated variant, so test it first.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        content_segment = _path_segment("content_id", content_id)
        url = f"{self._transactional_url(transactional_id)}/content/{content_segment}"
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def update_transactional_message_language(self, transactional_id, language, content):
        """Update the content variant of a transactional message for a language.

        ``language`` works as in :meth:`get_transactional_message_language` and
        ``content`` as in :meth:`update_transactional_message_content`: only the fields
        sent change.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._transactional_language_url(transactional_id, language)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def _transactional_url(self, transactional_id):
        return f"{self.url}/v1/transactional/{_path_segment('transactional_id', transactional_id)}"

    def _transactional_language_url(self, transactional_id, language):
        if language is None:
            raise CustomerIOException("language is required")
        language_segment = quote(str(language), safe="")
        return f"{self._transactional_url(transactional_id)}/language/{language_segment}"

    def list_broadcasts(self):
        """Return the API-triggered broadcasts in the workspace (``{"broadcasts": [...]}``)."""
        resp = self.send_request("GET", self.url + "/v1/broadcasts")
        return resp.json()

    def get_broadcast(self, broadcast_id):
        """Return the broadcast with the given id (``{"broadcast": {...}}``)."""
        resp = self.send_request("GET", self._broadcast_url(broadcast_id))
        return resp.json()

    def get_broadcast_actions(self, broadcast_id, start=None, limit=None, sort=None):
        """Return the actions (messages and other steps) of a broadcast.

        The response is ``{"actions": [...]}``, plus ``"next"`` when there are more
        actions. All filters are optional: ``start`` is the ``next`` cursor from a
        previous page, ``limit`` is the page size (the API defaults to 10), and
        ``sort`` is ``"asc"`` (the default) or ``"desc"``.
        """
        query = _query_string({"start": start, "limit": limit, "sort": sort})
        resp = self.send_request("GET", self._broadcast_url(broadcast_id) + "/actions" + query)
        return resp.json()

    def get_broadcast_action(self, broadcast_id, action_id):
        """Return one action of a broadcast (``{"action": {...}}``)."""
        url = self._broadcast_action_url(broadcast_id, action_id)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_action_language(self, broadcast_id, action_id, language):
        """Return the translation of a broadcast action for a language.

        ``language`` is a language tag such as ``"fr"``. An empty string selects the
        default language.
        """
        url = self._broadcast_action_language_url(broadcast_id, action_id, language)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_action_metrics(self, broadcast_id, action_id, period=None, steps=None):
        """Return delivery metrics for one broadcast action over time.

        ``period`` is ``"hours"``, ``"days"``, ``"weeks"`` or ``"months"`` and ``steps`` is
        the number of periods to return. Both are optional. The metrics cover the
        action's own channel.
        """
        query = _query_string({"period": period, "steps": steps})
        url = self._broadcast_action_url(broadcast_id, action_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_action_metrics_links(
        self, broadcast_id, action_id, period=None, steps=None, unique=None
    ):
        """Return link click metrics for one broadcast action over time.

        ``period`` and ``steps`` work as in :meth:`get_broadcast_action_metrics`.
        ``unique=True`` counts each person once per link.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._broadcast_action_url(broadcast_id, action_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_messages(
        self,
        broadcast_id,
        start=None,
        limit=None,
        metric=None,
        type=None,
        start_ts=None,
        end_ts=None,
        get_tracked_responses=None,
    ):
        """Return the deliveries (individual messages) sent by a broadcast.

        All filters are optional. ``start`` is the ``next`` cursor from a previous page,
        ``metric`` (such as ``"delivered"``) and ``type`` (a channel such as
        ``"email"``) filter the deliveries, ``start_ts`` and ``end_ts``
        are Unix timestamps, and ``get_tracked_responses=True`` adds in-app survey
        responses to each delivery.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "metric": metric,
                "type": type,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "get_tracked_responses": get_tracked_responses,
            }
        )
        url = self._broadcast_url(broadcast_id) + "/messages" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_metrics(self, broadcast_id, period=None, steps=None, type=None):
        """Return delivery metrics for a broadcast over time.

        ``period`` and ``steps`` work as in :meth:`get_broadcast_action_metrics`.
        ``type`` limits the report to one channel, such as ``"email"`` or ``"push"``.
        """
        query = _query_string({"period": period, "steps": steps, "type": type})
        url = self._broadcast_url(broadcast_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_metrics_links(self, broadcast_id, period=None, steps=None, unique=None):
        """Return link click metrics for a broadcast over time.

        ``period`` and ``steps`` work as in :meth:`get_broadcast_action_metrics`.
        ``unique=True`` counts each person once per link.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._broadcast_url(broadcast_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_broadcast_triggers(self, broadcast_id, start=None, limit=None):
        """Return the API triggers sent for a broadcast (``{"triggers": [...]}``), newest first.

        Both filters are optional: ``limit`` is the page size (the API defaults to 10),
        and ``start`` is a trigger id; the page holds the triggers older than it. To read
        the next page, pass the id of the last trigger on the current one. Stop when a page
        is empty or its last trigger has id 1: the API reads ``start=1`` as no ``start`` and
        returns the newest triggers again, so following it would loop forever.
        """
        query = _query_string({"start": start, "limit": limit})
        resp = self.send_request("GET", self._broadcast_url(broadcast_id) + "/triggers" + query)
        return resp.json()

    def update_broadcast_action(self, broadcast_id, action_id, content):
        """Change the content of a broadcast action and return it (``{"action": {...}}``).

        ``content`` is a dict of the fields to change, such as ``subject``, ``body``,
        ``preheader_text`` or ``sending_state`` (``"automatic"``, ``"draft"`` or
        ``"off"``); a webhook action also takes ``url``, ``method`` and ``headers``. Only
        the fields you send change. Content made with Design Studio, other than SMS, is
        managed through the Design Studio API instead. The broadcast's next sends use the
        new content, so test it first.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._broadcast_action_url(broadcast_id, action_id)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def update_broadcast_action_language(self, broadcast_id, action_id, language, content):
        """Change the translation of a broadcast action for a language and return it.

        ``language`` works as in :meth:`get_broadcast_action_language` and ``content``
        as in :meth:`update_broadcast_action`. Only the fields you send change.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._broadcast_action_language_url(broadcast_id, action_id, language)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def _broadcast_url(self, broadcast_id):
        return f"{self.url}/v1/broadcasts/{_path_segment('broadcast_id', broadcast_id)}"

    def _broadcast_action_url(self, broadcast_id, action_id):
        action = _path_segment("action_id", action_id)
        return f"{self._broadcast_url(broadcast_id)}/actions/{action}"

    def _broadcast_action_language_url(self, broadcast_id, action_id, language):
        if language is None:
            raise CustomerIOException("language is required")
        language_segment = quote(str(language), safe="")
        return f"{self._broadcast_action_url(broadcast_id, action_id)}/language/{language_segment}"

    def get_customers_by_email(self, email):
        """Return the people in the workspace with this email address.

        The response is ``{"results": [...]}``, one entry per person with their ``id``,
        ``email`` and ``cio_id``. The email is URL-encoded for you.
        """
        if not isinstance(email, str) or email == "":
            raise CustomerIOException("email is required")
        url = self.url + "/v1/customers" + _query_string({"email": email})
        resp = self.send_request("GET", url)
        return resp.json()

    def search_customers(self, filter, start=None, limit=None):
        """Return the people who match a filter, a page at a time.

        ``filter`` is a dict built from ``segment`` and ``attribute`` conditions,
        combined with ``and``, ``or`` and ``not``, for example
        ``{"and": [{"segment": {"id": 4}}]}``. The response is
        ``{"identifiers": [...], "ids": [...], "next": "..."}``; prefer ``identifiers``,
        since ``ids`` is an empty string for people without an ``id``. ``start`` is the
        ``next`` cursor from a previous page and ``limit`` is the page size (the API
        defaults to 50 and allows up to 1000). Both are optional.
        """
        if not isinstance(filter, dict) or not filter:
            raise CustomerIOException("filter is required")
        query = _query_string({"start": start, "limit": limit})
        resp = self.send_request("POST", self.url + "/v1/customers" + query, {"filter": filter})
        return resp.json()

    def get_customers_attributes(self, ids, id_type=None):
        """Return the attributes and devices of up to 100 people in one request.

        ``ids`` is a list of identifiers, all of the kind ``id_type`` names (see
        :meth:`get_customer_attributes`). The response is ``{"customers": [...]}``; people
        who don't exist are left out.
        """
        if not isinstance(ids, list) or not ids:
            raise CustomerIOException("ids must be a non-empty list")
        query = _query_string({"id_type": id_type})
        url = self.url + "/v1/customers/attributes" + query
        resp = self.send_request("POST", url, {"ids": self._stringify_list(ids)})
        return resp.json()

    def get_customer_attributes(self, customer_id, id_type=None):
        """Return a person's attributes, devices and identifiers (``{"customer": {...}}``).

        ``id_type`` says what kind of identifier ``customer_id`` is: ``"id"``,
        ``"email"``, ``"phone"`` or ``"cio_id"``. It is optional; without it the API
        treats ``customer_id`` as an ``id`` (or a ``cio_id``). ``email`` and ``phone``
        work only when they are enabled as identifiers in your workspace.
        """
        query = _query_string({"id_type": id_type})
        resp = self.send_request("GET", self._customer_url(customer_id) + "/attributes" + query)
        return resp.json()

    def get_customer_activities(
        self, customer_id, id_type=None, start=None, limit=None, type=None, name=None
    ):
        """Return a person's activities, such as events, attribute changes and messages.

        The response is ``{"activities": [...], "next": "..."}``. All filters are
        optional: ``id_type`` works as in :meth:`get_customer_attributes`, ``start`` is
        the ``next`` cursor from a previous page, ``limit`` is the page size (the API
        defaults to 10 and allows up to 100), ``type`` is an activity type such as
        ``"event"`` or ``"attribute_change"``, and ``name`` is the event or attribute
        name to match (the API accepts it only together with ``type``).
        """
        query = _query_string(
            {"id_type": id_type, "start": start, "limit": limit, "type": type, "name": name}
        )
        resp = self.send_request("GET", self._customer_url(customer_id) + "/activities" + query)
        return resp.json()

    def get_customer_messages(
        self, customer_id, id_type=None, start=None, limit=None, start_ts=None, end_ts=None
    ):
        """Return the deliveries (messages) sent to a person.

        The response is ``{"messages": [...], "next": "..."}``. All filters are
        optional: ``id_type`` works as in :meth:`get_customer_attributes`, ``start`` is
        the ``next`` cursor from a previous page, ``limit`` is the page size (the API
        defaults to 50 and allows up to 1000), and ``start_ts`` and ``end_ts`` are Unix
        timestamps.
        """
        query = _query_string(
            {
                "id_type": id_type,
                "start": start,
                "limit": limit,
                "start_ts": start_ts,
                "end_ts": end_ts,
            }
        )
        resp = self.send_request("GET", self._customer_url(customer_id) + "/messages" + query)
        return resp.json()

    def get_customer_relationships(self, customer_id, id_type=None, start=None, limit=None):
        """Return the objects a person is related to.

        The response is ``{"cio_relationships": [...], "next": "..."}``. All filters are
        optional: ``id_type`` works as in :meth:`get_customer_attributes`, ``start`` is
        the ``next`` cursor from a previous page, and ``limit`` is the page size (the API
        defaults to 50 and allows up to 1000).
        """
        query = _query_string({"id_type": id_type, "start": start, "limit": limit})
        url = self._customer_url(customer_id) + "/relationships" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_customer_segments(self, customer_id, id_type=None):
        """Return the segments a person belongs to (``{"segments": [...]}``).

        ``id_type`` works as in :meth:`get_customer_attributes`.
        """
        query = _query_string({"id_type": id_type})
        resp = self.send_request("GET", self._customer_url(customer_id) + "/segments" + query)
        return resp.json()

    def get_customer_subscription_preferences(self, customer_id, id_type=None, language=None):
        """Return a person's subscription preferences (``{"customer": {...}}``).

        The response holds the person's topic choices plus the subscription center's
        header, topic names and descriptions. ``id_type`` works as in
        :meth:`get_customer_attributes`, and ``language`` is a language tag such as
        ``"fr"`` to translate the text into. Both are optional.
        """
        query = _query_string({"id_type": id_type, "language": language})
        url = self._customer_url(customer_id) + "/subscription_preferences" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_customer_optouts(self, customer_id):
        """Return the senders and channels a person has opted out of.

        ``customer_id`` is the person's ``id`` or ``cio_id``. The response is
        ``{"optouts": [{"from": ..., "channel": ...}, ...]}``; an entry means the person
        is opted out of that sender on that channel (``"sms"`` or ``"whatsapp"``).
        """
        resp = self.send_request("GET", self._customer_url(customer_id) + "/optouts")
        return resp.json()

    def update_customer_optouts(self, customer_id, optouts):
        """Opt a person out of, or back in to, specific senders and channels.

        ``customer_id`` is the person's ``id`` or ``cio_id``. ``optouts`` is a non-empty
        list with one dict per sender and channel, sent as ``{"optouts": [...]}``:

        * ``from``: the sender, as :meth:`get_customer_optouts` reports it, for example
          a sender phone number such as ``"+15551234567"``.
        * ``optout``: ``True`` opts the person out of the sender, ``False`` opts them
          back in.
        * ``channel``: ``"sms"`` or ``"whatsapp"``; optional, the API defaults to
          ``"sms"``.

        The API checks each entry and answers 400 for a blank ``from`` or an unknown
        ``channel``. It processes the change asynchronously, so a read right after may
        not show it yet. Returns ``None``: the API answers 204 No Content.
        """
        url = self._customer_url(customer_id) + "/optouts"
        if not isinstance(optouts, list) or not optouts:
            raise CustomerIOException("optouts must be a non-empty list")
        self.send_request("PUT", url, {"optouts": optouts})

    def list_optouts(self, *, from_=None, start=None, limit=None):
        """Return a page of the people in the workspace who have opted out of a sender.

        The response is ``{"optouts": [...], "next": ...}``, with one item per person:
        ``customer_id`` (the person's id), ``cio_id`` and ``optouts``, the senders and
        channels the person has opted out of, as ``[{"from": ..., "channel": ...}]``
        with ``channel`` ``"sms"`` or ``"whatsapp"``. An entry means the person is
        opted out of that sender on that channel.

        The options are keyword-only, left out of the request when ``None``:

        * ``from_``: only people opted out of this sender on any channel, sent as
          ``from``. For SMS it's a sender phone number (E.164), an alphanumeric sender
          ID or a messaging service SID; for WhatsApp, the sender phone number.
        * ``start``: the ``next`` cursor from a previous page.
        * ``limit``: people per page, up to 1000; the default is 100.

        ``next`` is absent or empty on the last page.
        """
        query = _query_string({"from": from_, "start": start, "limit": limit})
        resp = self.send_request("GET", f"{self.url}/v1/optouts{query}")
        return resp.json()

    def _customer_url(self, customer_id):
        return f"{self.url}/v1/customers/{_path_segment('customer_id', customer_id)}"

    def list_segments(self):
        """Return the segments in the workspace (``{"segments": [...]}``).

        Archived segments are left out.
        """
        resp = self.send_request("GET", self.url + "/v1/segments")
        return resp.json()

    def get_segment(self, segment_id):
        """Return the segment with the given numeric id (``{"segment": {...}}``)."""
        resp = self.send_request("GET", self._segment_url(segment_id))
        return resp.json()

    def get_segment_customer_count(self, segment_id):
        """Return how many people are in a segment.

        The response is ``{"segment_id": ..., "count": ...}``.
        """
        resp = self.send_request("GET", self._segment_url(segment_id) + "/customer_count")
        return resp.json()

    def get_segment_membership(self, segment_id, start=None, limit=None):
        """Return the people in a segment, a page at a time.

        The response is ``{"segment_id": ..., "identifiers": [...], "ids": [...],
        "next": "..."}``; prefer ``identifiers``, since ``ids`` is an empty string for
        people without an ``id``. Both filters are optional: ``start`` is the ``next``
        cursor from a previous page (``next`` is empty on the last page), and ``limit``
        is the page size (the API defaults to 1000 and lowers anything above 30000 to
        30000). A page with nobody on it, such as an empty segment, has ``None`` for
        ``ids`` and ``identifiers``.
        """
        query = _query_string({"start": start, "limit": limit})
        resp = self.send_request("GET", self._segment_url(segment_id) + "/membership" + query)
        return resp.json()

    def get_segment_used_by(self, segment_id):
        """Return the automations and one-time sends that use a segment.

        The response is ``{"used_by": {"segment_id": ..., "campaigns": [...],
        "sent_newsletters": [...], "draft_newsletters": [...]}}``, each list holding ids.
        """
        resp = self.send_request("GET", self._segment_url(segment_id) + "/used_by")
        return resp.json()

    def create_segment(self, name, description=None):
        """Create an empty manual segment and return it (``{"segment": {...}}``).

        ``name`` is required and ``description`` is optional. The new segment's numeric
        ``id`` is in the response; add people to it with the Track API's
        :meth:`CustomerIO.add_customers_to_segment`. Data-driven segments can't be
        created this way.
        """
        if not isinstance(name, str) or name == "":
            raise CustomerIOException("name is required")
        segment = {"name": name}
        if description is not None:
            segment["description"] = description
        resp = self.send_request("POST", self.url + "/v1/segments", {"segment": segment})
        return resp.json()

    def delete_segment(self, segment_id):
        """Delete a manual segment by its numeric id.

        The API refuses (422) to delete a data-driven or snapshot segment, or a manual
        segment that another segment, an automation, an unsent one-time send or a SQL
        import uses; :meth:`get_segment_used_by` shows what uses it. Returns ``None``:
        the API answers 204 No Content.
        """
        self.send_request("DELETE", self._segment_url(segment_id))

    def _segment_url(self, segment_id):
        return f"{self.url}/v1/segments/{_path_segment('segment_id', segment_id)}"

    def list_exports(self):
        """Return the recent exports in the workspace (``{"exports": [...]}``), newest first.

        Each export has its ``id``, ``type`` (such as ``"customers"`` or
        ``"deliveries"``), ``status`` (``"pending"``, ``"done"`` or ``"failed"``) and
        row ``total``. ``exports`` is ``None`` when there are none.
        """
        resp = self.send_request("GET", self.url + "/v1/exports")
        return resp.json()

    def get_export(self, export_id):
        """Return the export with the given numeric id (``{"export": {...}}``).

        Its ``status`` is ``"done"`` once the file is ready for
        :meth:`download_export`.
        """
        resp = self.send_request("GET", self._export_url(export_id))
        return resp.json()

    def download_export(self, export_id):
        """Return a signed link to an export's file (``{"url": "..."}``).

        The link expires after 15 minutes, so fetch the file soon after; this call
        doesn't download it. The API answers 404 while the export isn't ready and
        410 once it has expired.
        """
        resp = self.send_request("GET", self._export_url(export_id) + "/download")
        return resp.json()

    def create_customers_export(self, filters, attributes=None):
        """Start an export of the people who match a filter and return it.

        ``filters`` is a dict built from ``segment`` and ``attribute`` conditions,
        combined with ``and``, ``or`` and ``not``, as in :meth:`search_customers`.
        ``attributes`` is an optional list of attribute names to add as columns. The
        response is ``{"export": {...}}``; the export runs in the background, so poll
        :meth:`get_export` with its ``id`` until its ``status`` is ``"done"``.
        """
        if not isinstance(filters, dict) or not filters:
            raise CustomerIOException("filters is required")
        body = {"filters": filters}
        if attributes is not None:
            body["attributes"] = attributes
        resp = self.send_request("POST", self.url + "/v1/exports/customers", body)
        return resp.json()

    def create_deliveries_export(
        self,
        *,
        newsletter_id=None,
        campaign_id=None,
        action_id=None,
        template_id=None,
        transactional_message_id=None,
        start=None,
        end=None,
        attributes=None,
        metric=None,
        drafts=None,
    ):
        """Start an export of deliveries (individual messages) and return it.

        All arguments are optional keywords, left out of the request when ``None``.
        The ids pick what to export from: a one-time send (``newsletter_id``), an
        automation (``campaign_id``), one action (``action_id``), one message template
        (``template_id``) or a transactional message (``transactional_message_id``).
        Send one; if you send several, only the first of ``action_id``,
        ``campaign_id``, ``template_id``, ``newsletter_id`` and
        ``transactional_message_id`` counts. With none, the export holds every
        delivery in the workspace for the time range.

        ``start`` and ``end`` are Unix timestamps of when deliveries were created.
        Without ``start``, the export covers the last 6 months, or every delivery of a
        one-time send; the API refuses a range longer than 1 year. ``attributes`` is
        a list of person attribute names to add as columns, ``metric`` keeps only
        deliveries with that metric (such as ``"delivered"`` or ``"clicked"``), and
        ``drafts=True`` exports drafts (messages not sent yet) instead of sent ones.

        The response is ``{"export": {...}}``; poll :meth:`get_export` with its
        ``id`` until its ``status`` is ``"done"``.
        """
        fields = {
            "newsletter_id": newsletter_id,
            "campaign_id": campaign_id,
            "action_id": action_id,
            "template_id": template_id,
            "transactional_message_id": transactional_message_id,
            "start": start,
            "end": end,
            "attributes": attributes,
            "metric": metric,
            "drafts": drafts,
        }
        body = {name: value for name, value in fields.items() if value is not None}
        resp = self.send_request("POST", self.url + "/v1/exports/deliveries", body)
        return resp.json()

    def _export_url(self, export_id):
        return f"{self.url}/v1/exports/{_path_segment('export_id', export_id)}"

    def list_object_types(self):
        """Return the object types in the workspace (``{"types": [...]}``).

        Each type has its ``id`` (an integer passed as a string; it is the
        ``object_type_id`` the other object calls take), ``name``, ``singular_name``,
        ``slug``, ``singular_slug``, ``enabled`` and ``icon``. Deleted types are left out.
        """
        resp = self.send_request("GET", self.url + "/v1/object_types")
        return resp.json()

    def find_objects(self, object_type_id, filter, start=None, limit=None):
        """Return the objects of one type that match a filter, a page at a time.

        ``object_type_id`` is a type's ``id`` from :meth:`list_object_types`; it is sent
        as a string, as the API requires. ``filter`` is a dict built from
        ``object_attribute`` conditions, combined with ``and``, ``or`` and ``not``,
        for example
        ``{"object_attribute": {"field": "name", "operator": "exists", "type_id": "1"}}``;
        each ``object_attribute`` needs a ``type_id`` matching ``object_type_id``.

        The response is ``{"identifiers": [...], "ids": [...], "next": "..."}``: each
        identifier holds the object's ``object_id`` and ``cio_object_id``, and ``ids``
        holds the ``object_id`` values alone. ``start`` is the ``next`` cursor from a
        previous page (``next`` is empty on the last page) and ``limit`` is the page size
        (the API defaults to 50 and allows up to 1000). Both are optional. An object can
        show up on more than one page, and a type that doesn't exist returns empty
        lists. This call only reads; it changes no objects.
        """
        if object_type_id is None or object_type_id == "":
            raise CustomerIOException("object_type_id is required")
        if not isinstance(filter, dict) or not filter:
            raise CustomerIOException("filter is required")
        query = _query_string({"start": start, "limit": limit})
        body = {"object_type_id": str(object_type_id), "filter": filter}
        resp = self.send_request("POST", self.url + "/v1/objects" + query, body)
        return resp.json()

    def get_object_attributes(self, object_type_id, object_id, id_type=None):
        """Return an object's attributes and identifiers (``{"object": {...}}``).

        ``object_type_id`` is a type's ``id`` from :meth:`list_object_types`.
        ``id_type`` says what kind of identifier ``object_id`` is: ``"object_id"`` (the
        id you gave the object; the API's default) or ``"cio_object_id"`` (the id
        Customer.io assigned). It is optional. The object holds ``attributes``,
        ``timestamps`` (when each attribute was set, as Unix timestamps),
        ``identifiers`` and ``object_type_id``.
        """
        query = _query_string({"id_type": id_type})
        url = self._object_url(object_type_id, object_id) + "/attributes" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_object_relationships(
        self, object_type_id, object_id, id_type=None, start=None, limit=None
    ):
        """Return the people related to an object, a page at a time.

        The response is ``{"cio_relationships": [...], "next": "..."}``, each entry
        holding a person's ``identifiers``. All filters are optional: ``id_type`` works
        as in :meth:`get_object_attributes`, ``start`` is the ``next`` cursor from a
        previous page (``next`` is empty on the last page), and ``limit`` is the page
        size (the API defaults to 50 and allows up to 1000).
        """
        query = _query_string({"id_type": id_type, "start": start, "limit": limit})
        url = self._object_url(object_type_id, object_id) + "/relationships" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def _object_url(self, object_type_id, object_id):
        object_type = _path_segment("object_type_id", object_type_id)
        return f"{self.url}/v1/objects/{object_type}/{_path_segment('object_id', object_id)}"

    def list_activities(
        self,
        *,
        start=None,
        limit=None,
        type=None,
        name=None,
        deleted=None,
        customer_id=None,
        id_type=None,
    ):
        """Return the activities across the workspace, newest first, a page at a time.

        The response is ``{"activities": [...], "next": "..."}``, like the workspace's
        activity log; the API guarantees the past 30 days only. All filters are
        optional and keyword-only: ``start`` is the ``next`` cursor from a previous
        page, ``limit`` is the page size (the API defaults to 10 and allows up to 100),
        ``type`` is an activity type such as ``"event"`` or ``"attribute_change"``,
        and ``name`` is the event or attribute name to match (the API accepts it only
        together with ``type``). ``deleted=True`` adds the activities of people who
        were deleted. ``customer_id`` keeps one person's activities, and ``id_type``
        says what kind of identifier it is, as in :meth:`get_customer_attributes`.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "type": type,
                "name": name,
                "deleted": deleted,
                "customer_id": customer_id,
                "id_type": id_type,
            }
        )
        resp = self.send_request("GET", self.url + "/v1/activities" + query)
        return resp.json()

    def list_messages(
        self,
        *,
        start=None,
        limit=None,
        type=None,
        metric=None,
        drafts=None,
        campaign_id=None,
        newsletter_id=None,
        action_id=None,
        start_ts=None,
        end_ts=None,
        get_tracked_responses=None,
    ):
        """Return the deliveries (individual messages) across the workspace, a page at a time.

        The response is ``{"messages": [...], "next": "..."}``. All filters are
        optional and keyword-only: ``start`` is the ``next`` cursor from a previous
        page, ``limit`` is the page size (the API defaults to 50 and allows up to
        1000), ``type`` is a channel such as ``"email"`` or ``"push"``, and ``metric``
        (such as ``"delivered"``) keeps the deliveries with that metric.
        ``drafts=True`` returns drafts (messages not sent yet) instead of sent ones.
        ``campaign_id``, ``newsletter_id`` and ``action_id`` keep the deliveries of one
        campaign, newsletter or action; send at most one of them, or the API answers
        400. ``start_ts`` and ``end_ts`` are Unix timestamps; the API searches six
        months at most, the most recent six months by default.
        ``get_tracked_responses=True`` adds in-app survey responses to each delivery.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "type": type,
                "metric": metric,
                "drafts": drafts,
                "campaign_id": campaign_id,
                "newsletter_id": newsletter_id,
                "action_id": action_id,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "get_tracked_responses": get_tracked_responses,
            }
        )
        resp = self.send_request("GET", self.url + "/v1/messages" + query)
        return resp.json()

    def get_message(self, message_id, *, get_tracked_responses=None):
        """Return one delivery (``{"message": {...}}``) with its metrics.

        ``message_id`` is the delivery id, such as the ``id`` of an item from
        :meth:`list_messages`. ``get_tracked_responses=True`` (keyword-only) adds the
        delivery's in-app survey responses.
        """
        query = _query_string({"get_tracked_responses": get_tracked_responses})
        resp = self.send_request("GET", self._message_url(message_id) + query)
        return resp.json()

    def get_archived_message(self, message_id):
        """Return the archived copy of a delivery (``{"archived_message": {...}}``).

        The copy holds what was sent, such as the recipient, subject and body. The
        API allows 100 of these calls per day by default and answers 429 past that.
        """
        resp = self.send_request("GET", self._message_url(message_id) + "/archived_message")
        return resp.json()

    def _message_url(self, message_id):
        return f"{self.url}/v1/messages/{_path_segment('message_id', message_id)}"

    def list_snippets(self):
        """Return the snippets in the workspace (``{"snippets": [...]}``).

        Snippets are pieces of reusable content, like a common footer for your emails.
        Each snippet has its ``name``, ``value`` and ``updated_at`` (a Unix timestamp).
        """
        resp = self.send_request("GET", self.url + "/v1/snippets")
        return resp.json()

    def create_snippet(self, name, value):
        """Create a snippet and return it (``{"snippet": {...}}``).

        ``name`` is the snippet's unique name and ``value`` its content, in plain text
        or Liquid; both are required strings, and the API trims leading and trailing
        whitespace from them. The API answers 422 when a snippet with that name
        already exists, when either is blank, or when the Liquid in ``value`` doesn't
        validate.
        """
        body = _snippet_body(name, value)
        resp = self.send_request("POST", self.url + "/v1/snippets", body)
        return resp.json()

    def update_snippet(self, name, value):
        """Create or update the snippet with that name and return it (``{"snippet": {...}}``).

        When no snippet has ``name``, this creates one; otherwise the existing snippet
        gets the new ``value``. Takes ``name`` and ``value`` like :meth:`create_snippet`.
        """
        body = _snippet_body(name, value)
        resp = self.send_request("PUT", self.url + "/v1/snippets", body)
        return resp.json()

    def delete_snippet(self, name):
        """Delete a snippet by its name.

        Only a snippet that is not in use can be deleted: the API answers 400 for a
        snippet that is in use, and 404 for one that doesn't exist. Returns ``None``:
        the API answers 204 No Content.
        """
        self.send_request("DELETE", self._snippet_url(name))

    def _snippet_url(self, name):
        return f"{self.url}/v1/snippets/{_path_segment('name', name)}"

    def list_reporting_webhooks(self):
        """Return the reporting webhooks in the workspace (``{"reporting_webhooks": [...]}``).

        Reporting webhooks post message and subscription events, like ``email_sent`` or
        ``customer_unsubscribed``, to a URL of yours. Each webhook has its numeric
        ``id``, ``name``, ``endpoint``, ``events`` and settings. ``reporting_webhooks``
        is ``None`` when there are none.
        """
        resp = self.send_request("GET", self.url + "/v1/reporting_webhooks")
        return resp.json()

    def create_reporting_webhook(self, webhook):
        """Create a reporting webhook and return it (``{"id": ..., "name": ..., ...}``).

        ``webhook`` is a dict sent as given, like ``{"name": "Deliveries",
        "endpoint": "https://example.com/hook", "events": ["email_delivered"]}``:

        * ``endpoint``: the URL to post events to; a non-empty string, required.
        * ``events``: the event types to post, like ``"email_sent"`` or
          ``"customer_unsubscribed"``; an enabled webhook needs at least one.
        * ``name``: the webhook's name.
        * ``disabled``: ``True`` to create the webhook without posting events.
        * ``full_resolution``: ``True`` to post every open and click, ``False`` (the
          default) to post only unique ones.
        * ``with_content``: ``True`` to add the message content to ``sent`` events, and
          more detail to some subscription and consent events.

        Unless ``disabled`` is ``True``, the webhook starts posting events to the
        endpoint as soon as it is created.
        """
        if not isinstance(webhook, dict):
            raise CustomerIOException("webhook is required")
        endpoint = webhook.get("endpoint")
        if not isinstance(endpoint, str) or endpoint == "":
            raise CustomerIOException("endpoint is required")
        resp = self.send_request("POST", self.url + "/v1/reporting_webhooks", webhook)
        return resp.json()

    def get_reporting_webhook(self, webhook_id):
        """Return the reporting webhook with the given numeric id (``{"id": ..., ...}``)."""
        resp = self.send_request("GET", self._reporting_webhook_url(webhook_id))
        return resp.json()

    def update_reporting_webhook(self, webhook_id, updates):
        """Update a reporting webhook by its numeric id and return it (``{"id": ..., ...}``).

        ``updates`` is a dict of the fields to change, sent as given, like
        ``{"disabled": True}`` or ``{"events": ["email_sent", "email_bounced"]}``; it
        takes the fields :meth:`create_reporting_webhook` takes. Only those fields
        change, and ``events`` replaces the whole list.
        """
        if not isinstance(updates, dict):
            raise CustomerIOException("updates is required")
        url = self._reporting_webhook_url(webhook_id)
        resp = self.send_request("PUT", url, updates)
        return resp.json()

    def delete_reporting_webhook(self, webhook_id):
        """Delete a reporting webhook by its numeric id, which stops its events.

        Returns ``None``: the API answers with no content.
        """
        self.send_request("DELETE", self._reporting_webhook_url(webhook_id))

    def _reporting_webhook_url(self, webhook_id):
        return f"{self.url}/v1/reporting_webhooks/{_path_segment('webhook_id', webhook_id)}"

    def list_campaigns(self):
        """Return the campaigns (automations) in the workspace (``{"campaigns": [...]}``)."""
        resp = self.send_request("GET", self.url + "/v1/campaigns")
        return resp.json()

    def get_campaign(self, campaign_id):
        """Return the campaign with the given numeric id (``{"campaign": {...}}``)."""
        resp = self.send_request("GET", self._campaign_url(campaign_id))
        return resp.json()

    def get_campaign_actions(self, campaign_id, *, start=None, limit=None, sort=None):
        """Return the actions (messages and other steps) of a campaign.

        The response is ``{"actions": [...]}``, plus ``"next"`` when there are more
        actions. A message with translations has one action per language. All filters
        are optional and keyword-only: ``start`` is the ``next`` cursor from a previous
        page, ``limit`` is the page size (the API defaults to 10), and ``sort`` is
        ``"asc"`` (the default) or ``"desc"``.
        """
        query = _query_string({"start": start, "limit": limit, "sort": sort})
        resp = self.send_request("GET", self._campaign_url(campaign_id) + "/actions" + query)
        return resp.json()

    def get_campaign_action(self, campaign_id, action_id):
        """Return one action of a campaign (``{"action": {...}}``)."""
        resp = self.send_request("GET", self._campaign_action_url(campaign_id, action_id))
        return resp.json()

    def get_campaign_action_language(self, campaign_id, action_id, language):
        """Return the translation of a campaign action for a language.

        ``language`` is a language tag such as ``"fr"``. An empty string selects the
        default language.
        """
        url = self._campaign_action_language_url(campaign_id, action_id, language)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_action_metrics(
        self, campaign_id, action_id, *, version=None, start=None, end=None, res=None, tz=None
    ):
        """Return delivery metrics for one campaign action over time.

        All options are optional and keyword-only. Send ``version="2"`` with ``start``
        and ``end`` (Unix timestamps) and ``res`` (``"hours"``, ``"days"``, ``"weeks"``
        or ``"months"``) to choose the window, in the time zone ``tz`` (such as
        ``"America/New_York"``; UTC by default). Without ``version``, the API answers
        with its version 1 window, in Eastern time. The reference marks version 1's
        ``period`` and ``steps`` deprecated here, so unlike
        :meth:`get_broadcast_action_metrics` this method doesn't take them.

        For a message with translations, pass the action's
        ``multi_language_branch_action_id`` as ``action_id`` to get the total across
        languages plus a ``language_variants`` breakdown.
        """
        query = _query_string(
            {"version": version, "start": start, "end": end, "res": res, "tz": tz}
        )
        url = self._campaign_action_url(campaign_id, action_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_action_metrics_links(
        self, campaign_id, action_id, *, period=None, steps=None, unique=None
    ):
        """Return link click metrics for one campaign action over time.

        All options are optional and keyword-only: ``period`` is ``"hours"``,
        ``"days"``, ``"weeks"`` or ``"months"``, ``steps`` is the number of periods to
        return, and ``unique=True`` counts each person once per link.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._campaign_action_url(campaign_id, action_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_metrics(
        self, campaign_id, *, version=None, start=None, end=None, res=None, tz=None, type=None
    ):
        """Return delivery metrics for a campaign over time.

        ``version``, ``start``, ``end``, ``res`` and ``tz`` work as in
        :meth:`get_campaign_action_metrics`. ``type`` limits the report to one channel,
        such as ``"email"`` or ``"push"``. All are optional and keyword-only.
        """
        query = _query_string(
            {
                "version": version,
                "start": start,
                "end": end,
                "res": res,
                "tz": tz,
                "type": type,
            }
        )
        url = self._campaign_url(campaign_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_metrics_links(self, campaign_id, *, period=None, steps=None, unique=None):
        """Return link click metrics for a campaign over time.

        ``period``, ``steps`` and ``unique`` work as in
        :meth:`get_campaign_action_metrics_links`. All are optional and keyword-only.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._campaign_url(campaign_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_journey_metrics(self, campaign_id, start, end, resolution):
        """Return the journey metrics of a campaign (``{"journey_metric": {...}}``).

        Each metric, such as ``started`` or ``converted``, is a list with one count per
        ``resolution`` step: the journeys that started in that step and went on to reach
        the metric. ``start`` and ``end`` are Unix timestamps and ``resolution`` is
        ``"hours"``, ``"days"``, ``"weeks"`` or ``"months"``. All three are required.
        """
        for name, value in (("start", start), ("end", end), ("resolution", resolution)):
            if value is None or value == "":
                raise CustomerIOException(f"{name} is required")
        query = _query_string({"start": start, "end": end, "resolution": resolution})
        url = self._campaign_url(campaign_id) + "/journey_metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_campaign_messages(
        self,
        campaign_id,
        *,
        start=None,
        limit=None,
        type=None,
        metric=None,
        drafts=None,
        start_ts=None,
        end_ts=None,
        get_tracked_responses=None,
    ):
        """Return the deliveries (individual messages) sent by a campaign, a page at a time.

        The response is ``{"messages": [...], "next": "..."}``. All filters are
        optional and keyword-only: ``start`` is the ``next`` cursor from a previous
        page, ``limit`` is the page size (the API defaults to 50 and allows up to
        1000), ``type`` is a channel such as ``"email"``, and ``metric`` (such as
        ``"delivered"``) keeps the deliveries with that metric. ``drafts=True`` returns
        drafts instead of sent messages. ``start_ts`` and ``end_ts`` are Unix
        timestamps; the API searches six months at most, the most recent six months by
        default. ``get_tracked_responses=True`` adds in-app survey responses to each
        delivery.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "type": type,
                "metric": metric,
                "drafts": drafts,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "get_tracked_responses": get_tracked_responses,
            }
        )
        url = self._campaign_url(campaign_id) + "/messages" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def update_campaign_action(self, campaign_id, action_id, content):
        """Change the content of a campaign action and return it (``{"action": {...}}``).

        ``content`` is a dict of the fields to change, such as ``subject``, ``body``,
        ``preheader_text`` or ``sending_state`` (``"automatic"``, ``"draft"`` or
        ``"off"``); a webhook action also takes ``url``, ``method`` and ``headers``. Only
        the fields you send change. Content made with Design Studio, other than SMS, is
        managed through the Design Studio API instead. The campaign's next sends use the
        new content, so test it first.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._campaign_action_url(campaign_id, action_id)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def update_campaign_action_language(self, campaign_id, action_id, language, content):
        """Change the translation of a campaign action for a language and return it.

        ``language`` works as in :meth:`get_campaign_action_language` and ``content``
        as in :meth:`update_campaign_action`. Only the fields you send change.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._campaign_action_language_url(campaign_id, action_id, language)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def trigger_broadcast(self, broadcast_id, request=None):
        """Trigger an API-triggered broadcast and return the trigger (``{"id": ...}``).

        ``request`` is a :class:`TriggerBroadcastRequest` or a dict with the same keys,
        sent as the request body. Leave it out, or give no audience, to send to the
        recipients saved on the broadcast. Give at most one of ``recipients``, ``ids``,
        ``emails``, ``phones``, ``per_user_data`` and ``data_file_url``; more than one
        raises :class:`CustomerIOException` before anything is sent. The returned
        ``id`` is the trigger id for :meth:`get_broadcast_trigger_status`,
        :meth:`get_broadcast_trigger_errors` and :meth:`cancel_broadcast_trigger`.

        The API accepts one trigger request every 10 seconds across the workspace and
        answers 429 to the next one; a 422 names a trigger id whose errors you can read
        with :meth:`get_broadcast_trigger_errors`.
        """
        if request is None:
            request = {}
        elif isinstance(request, TriggerBroadcastRequest):
            request = request._to_dict()
        elif not isinstance(request, dict):
            raise CustomerIOException("request must be a dict or a TriggerBroadcastRequest")
        audience = [
            field for field in TRIGGER_BROADCAST_AUDIENCE_FIELDS if request.get(field) is not None
        ]
        if len(audience) > 1:
            raise CustomerIOException(
                "only one of " + ", ".join(TRIGGER_BROADCAST_AUDIENCE_FIELDS) + " can be given"
            )
        resp = self.send_request("POST", self._broadcast_triggers_url(broadcast_id), request)
        return resp.json()

    def get_broadcast_trigger_status(self, broadcast_id, trigger_id):
        """Return a broadcast trigger and its progress (``{"trigger": {...}}``).

        ``trigger_id`` is the ``id`` that :meth:`trigger_broadcast` returned, or one
        from :meth:`get_broadcast_triggers`.
        """
        resp = self.send_request("GET", self._broadcast_trigger_url(broadcast_id, trigger_id))
        return resp.json()

    def get_broadcast_trigger_errors(self, broadcast_id, trigger_id, *, start=None, limit=None):
        """Return the audience errors of a broadcast trigger, a page at a time.

        The response is ``{"errors": [...], "next": ...}``, each error a string like
        ``"line 2: ..."`` about one entry of the audience or data file. Both options
        are optional and keyword-only: ``start`` is the ``next`` value from the previous
        page and ``limit`` is the page size. Stop when ``next`` is ``0`` or missing.
        """
        query = _query_string({"start": start, "limit": limit})
        url = self._broadcast_trigger_url(broadcast_id, trigger_id) + "/errors" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def cancel_broadcast_trigger(self, broadcast_id, trigger_id):
        """Cancel a broadcast trigger scheduled with ``scheduled_at`` before it fires.

        Returns the trigger with ``cancelled_at`` set (``{"trigger": {...}}``). A trigger
        with a ``rate_limit`` can also be cancelled while it sends: no more people enter
        the broadcast, and people who already entered continue through the workflow.
        The API answers 409, raised as :class:`CustomerIOException`, when the trigger is
        resolving its audience, sending without a ``rate_limit``, or already sent.
        Cancelling a trigger doesn't cancel the broadcast, so you can trigger it again.
        """
        url = self._broadcast_trigger_url(broadcast_id, trigger_id) + "/cancel"
        resp = self.send_request("POST", url)
        return resp.json()

    def _campaign_url(self, campaign_id):
        return f"{self.url}/v1/campaigns/{_path_segment('campaign_id', campaign_id)}"

    def _campaign_action_url(self, campaign_id, action_id):
        action = _path_segment("action_id", action_id)
        return f"{self._campaign_url(campaign_id)}/actions/{action}"

    def _campaign_action_language_url(self, campaign_id, action_id, language):
        if language is None:
            raise CustomerIOException("language is required")
        language_segment = quote(str(language), safe="")
        return f"{self._campaign_action_url(campaign_id, action_id)}/language/{language_segment}"

    def _broadcast_triggers_url(self, broadcast_id):
        # Checked here first so a missing id is reported as broadcast_id.
        _path_segment("broadcast_id", broadcast_id)
        return self._campaign_url(broadcast_id) + "/triggers"

    def _broadcast_trigger_url(self, broadcast_id, trigger_id):
        triggers_url = self._broadcast_triggers_url(broadcast_id)
        return f"{triggers_url}/{_path_segment('trigger_id', trigger_id)}"

    def list_newsletters(self, *, start=None, limit=None, sort=None):
        """Return the one-time sends (newsletters) in the workspace.

        The response is ``{"newsletters": [...]}``, plus ``"next"`` when there are
        more. All filters are optional and keyword-only: ``start`` is the ``next``
        cursor from a previous page, ``limit`` is the page size (up to 100), and
        ``sort`` is ``"asc"`` or ``"desc"``.
        """
        query = _query_string({"start": start, "limit": limit, "sort": sort})
        resp = self.send_request("GET", self.url + "/v1/newsletters" + query)
        return resp.json()

    def get_newsletter(self, newsletter_id):
        """Return the one-time send with the given numeric id (``{"newsletter": {...}}``)."""
        resp = self.send_request("GET", self._newsletter_url(newsletter_id))
        return resp.json()

    def get_newsletter_contents(self, newsletter_id):
        """Return the content variants of a one-time send (``{"contents": [...]}``).

        A one-time send has one variant per language in a multi-language message, or
        per message in an A/B test.
        """
        resp = self.send_request("GET", self._newsletter_url(newsletter_id) + "/contents")
        return resp.json()

    def get_newsletter_content(self, newsletter_id, content_id):
        """Return one content variant of a one-time send (``{"content": {...}}``)."""
        resp = self.send_request("GET", self._newsletter_content_url(newsletter_id, content_id))
        return resp.json()

    def get_newsletter_language(self, newsletter_id, language):
        """Return the content variant of a one-time send for a language.

        ``language`` is a language tag such as ``"fr"``. An empty string selects the
        default language. The API answers 400 when the one-time send has no variant
        in that language.
        """
        url = self._newsletter_language_url(newsletter_id, language)
        resp = self.send_request("GET", url)
        return resp.json()

    def get_newsletter_metrics(self, newsletter_id, *, period=None, steps=None):
        """Return delivery metrics for a one-time send over time.

        Both options are optional and keyword-only: ``period`` is ``"hours"``,
        ``"days"``, ``"weeks"`` or ``"months"`` and ``steps`` is the number of periods
        to return.
        """
        query = _query_string({"period": period, "steps": steps})
        url = self._newsletter_url(newsletter_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_newsletter_metrics_links(self, newsletter_id, *, period=None, steps=None, unique=None):
        """Return link click metrics for a one-time send over time.

        ``period`` and ``steps`` work as in :meth:`get_newsletter_metrics`.
        ``unique=True`` counts each person once per link. All are optional and
        keyword-only.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._newsletter_url(newsletter_id) + "/metrics/links" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_newsletter_content_metrics(self, newsletter_id, content_id, *, period=None, steps=None):
        """Return delivery metrics for one content variant of a one-time send.

        ``period`` and ``steps`` work as in :meth:`get_newsletter_metrics`. Both are
        optional and keyword-only.
        """
        query = _query_string({"period": period, "steps": steps})
        url = self._newsletter_content_url(newsletter_id, content_id) + "/metrics" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_newsletter_content_metrics_links(
        self, newsletter_id, content_id, *, period=None, steps=None, unique=None
    ):
        """Return link click metrics for one content variant of a one-time send.

        ``period`` and ``steps`` work as in :meth:`get_newsletter_metrics`.
        ``unique=True`` counts each person once per link, like
        :meth:`get_newsletter_metrics_links`. All are optional and keyword-only.
        """
        query = _query_string({"period": period, "steps": steps, "unique": unique})
        url = self._newsletter_content_url(newsletter_id, content_id) + "/metrics/links"
        resp = self.send_request("GET", url + query)
        return resp.json()

    def get_newsletter_messages(
        self,
        newsletter_id,
        *,
        start=None,
        limit=None,
        metric=None,
        start_ts=None,
        end_ts=None,
        get_tracked_responses=None,
    ):
        """Return the deliveries (individual messages) of a one-time send, a page at a time.

        The response is ``{"messages": [...], "next": "..."}``. All filters are
        optional and keyword-only: ``start`` is the ``next`` cursor from a previous
        page, ``limit`` is the page size, and ``metric`` (such as ``"delivered"``)
        keeps the deliveries with that metric. ``start_ts`` and ``end_ts`` are Unix
        timestamps; without them the API returns the whole send, and a range longer
        than six months returns the six months up to the later timestamp.
        ``get_tracked_responses=True`` adds in-app survey responses to each delivery.
        """
        query = _query_string(
            {
                "start": start,
                "limit": limit,
                "metric": metric,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "get_tracked_responses": get_tracked_responses,
            }
        )
        url = self._newsletter_url(newsletter_id) + "/messages" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def get_newsletter_test_groups(self, newsletter_id):
        """Return the A/B test groups of a one-time send (``{"test_groups": [...]}``).

        Each group has its ``id`` and the ``content_ids`` of its variants.
        """
        resp = self.send_request("GET", self._newsletter_url(newsletter_id) + "/test_groups")
        return resp.json()

    def get_newsletter_test_group_language(self, newsletter_id, test_group_id, language):
        """Return the content variant of a one-time send A/B test group for a language.

        The response is ``{"content": {...}}``. ``test_group_id`` is an ``id`` from
        :meth:`get_newsletter_test_groups`. ``language`` works as in
        :meth:`get_newsletter_language`: an empty string selects the group's default
        language, and the API answers 400 when the group has no variant in that language.
        """
        url = self._newsletter_test_group_language_url(newsletter_id, test_group_id, language)
        resp = self.send_request("GET", url)
        return resp.json()

    def update_newsletter_content(self, newsletter_id, content_id, content):
        """Change one content variant of a one-time send and return it (``{"content": {...}}``).

        ``content`` is a dict of the fields to change, such as ``subject``, ``body``,
        ``preheader_text``, ``from_id`` or ``reply_to_id``. Only the fields you send
        change. Content made with the drag-and-drop editor, and Design Studio emails,
        can't be changed through this request.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._newsletter_content_url(newsletter_id, content_id)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def create_newsletter_language(self, newsletter_id, content):
        """Add a translation to a one-time send and return the one-time send.

        The response is ``{"newsletter": {...}}``, with the new variant in
        ``content_ids``. ``content`` is a dict with the new variant's ``language``, such
        as ``"fr"``, and its content. Send the content the one-time send's channel
        requires, or the API answers 422: an email needs ``subject`` and ``body``, an SMS
        ``body``. Optional fields you leave out, such as ``preheader_text``, are copied
        from the default variant untranslated. You can't add a translation to a
        one-time send that has been sent. For a one-time send with A/B test groups, use
        :meth:`create_newsletter_test_group_language`.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._newsletter_url(newsletter_id) + "/language"
        resp = self.send_request("POST", url, content)
        return resp.json()

    def update_newsletter_language(self, newsletter_id, language, content):
        """Change the variant of a one-time send in one language and return it.

        The response is ``{"content": {...}}``. ``language`` works as in
        :meth:`get_newsletter_language` (an empty string updates the default language)
        and ``content`` as in :meth:`update_newsletter_content`: only the fields you
        send change. For a one-time send with A/B test groups, use
        :meth:`update_newsletter_test_group_language`.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._newsletter_language_url(newsletter_id, language)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def delete_newsletter_language(self, newsletter_id, language):
        """Delete the translation of a one-time send in one language, such as ``"fr"``.

        The default language can't be deleted, so ``language`` can't be empty. You
        can't delete a translation of a one-time send that has been sent. For a
        one-time send with A/B test groups, use
        :meth:`delete_newsletter_test_group_language`. Returns ``None``: the API answers
        204 No Content.
        """
        newsletter_url = self._newsletter_url(newsletter_id)
        language_segment = _path_segment("language", language)
        self.send_request("DELETE", f"{newsletter_url}/language/{language_segment}")

    def create_newsletter_test_group(self, newsletter_id):
        """Add an A/B test group to a one-time send and return the one-time send.

        The new group is a copy of the one-time send's current content. The request
        has no body. The response is ``{"newsletter": {...}}``, with the new group's
        variants in ``content_ids``. You can't add a test group to a one-time send that
        has been sent.
        """
        url = self._newsletter_url(newsletter_id) + "/test_groups"
        resp = self.send_request("POST", url)
        return resp.json()

    def create_newsletter_test_group_language(self, newsletter_id, test_group_id, content):
        """Add a translation to one A/B test group of a one-time send.

        Returns the one-time send (``{"newsletter": {...}}``), with the new variant in
        ``content_ids``. ``test_group_id`` is an ``id`` from
        :meth:`get_newsletter_test_groups`, and ``content`` works as in
        :meth:`create_newsletter_language`, including the content the channel requires.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._newsletter_test_group_url(newsletter_id, test_group_id) + "/language"
        resp = self.send_request("POST", url, content)
        return resp.json()

    def update_newsletter_test_group_language(
        self, newsletter_id, test_group_id, language, content
    ):
        """Change the variant of a one-time send A/B test group in one language.

        Returns the variant (``{"content": {...}}``). ``language`` works as in
        :meth:`get_newsletter_test_group_language` (an empty string updates the group's
        default language) and ``content`` as in :meth:`update_newsletter_content`: only
        the fields you send change.
        """
        if not isinstance(content, dict):
            raise CustomerIOException("content must be a dict")
        url = self._newsletter_test_group_language_url(newsletter_id, test_group_id, language)
        resp = self.send_request("PUT", url, content)
        return resp.json()

    def delete_newsletter_test_group_language(self, newsletter_id, test_group_id, language):
        """Delete the translation of a one-time send A/B test group in one language.

        As in :meth:`delete_newsletter_language`, the default language can't be
        deleted, so ``language`` can't be empty. Returns ``None``: the API answers 204
        No Content.
        """
        test_group_url = self._newsletter_test_group_url(newsletter_id, test_group_id)
        language_segment = _path_segment("language", language)
        self.send_request("DELETE", f"{test_group_url}/language/{language_segment}")

    def create_newsletter(self, newsletter):
        """Create a one-time send (newsletter) and return it (``{"newsletter": {...}}``).

        ``newsletter`` is a dict sent as given, like ``{"name": "Weekly update",
        "type": "email", "recipients": {...}, "subject": "This week", "body": "..."}``.
        The new one-time send's numeric ``id`` is in the response.

        * ``name``: a non-empty string, required.
        * ``type``: the channel, ``"email"``, ``"twilio"`` (SMS), ``"push"``,
          ``"web_push"``, ``"in_app"``, ``"inbox"`` or ``"webhook"``.
        * The audience, either ``recipients``, a filter of segment and attribute
          conditions, or ``recipient_file_url``, the URL of a CSV of recipients, not
          both. ``recipients`` is one outer ``and`` list with segment conditions inside
          an ``or`` list, like ``{"and": [{"or": [{"segment": {"id": 7}}]}]}``. The
          audience can't be changed later.
        * ``send_now``: ``True`` to send right away, or ``scheduled_at``: a Unix
          timestamp in the future to send at. With neither, it's created as a draft.
        * ``subscription_topic_id`` (required when the subscription center is
          enabled), ``tag_ids``, ``deduped``, ``expires_after`` and the rate limit
          settings :meth:`send_newsletter` takes.
        * The content the channel requires: an email needs ``subject`` and ``body``
          (and takes ``preheader_text``, ``body_plain``, ``layout_id`` and ``from`` or
          ``from_id``), an SMS or web push message ``body``, an in-app or inbox
          message ``body_json``, and a webhook ``body``, ``request_method`` and ``url``.
        * ``trigger_mode``: ``"none"`` (the default) for a one-time send, or ``"api"``
          to create a repeatable send that you trigger through the API. A repeatable
          send is not active after you create it: call :meth:`activate_newsletter`,
          then :meth:`trigger_newsletter`. It needs ``recipients``, and the API
          refuses ``send_now``, ``scheduled_at``, ``recipient_file_url`` and
          ``deduped`` on it. The response's ``trigger_mode`` shows the mode, and
          ``trigger_activated_at`` is ``None`` until you activate it. The API answers
          400 to any other ``trigger_mode``.

        Only ``name`` is checked before sending; the API refuses the rest with the
        reason. With ``send_now`` or ``scheduled_at``, the one-time send goes to real
        people: its whole audience.
        """
        if not isinstance(newsletter, dict):
            raise CustomerIOException("newsletter must be a dict")
        name = newsletter.get("name")
        if not isinstance(name, str) or name == "":
            raise CustomerIOException("name is required")
        resp = self.send_request("POST", self.url + "/v1/newsletters", newsletter)
        return resp.json()

    def delete_newsletter(self, newsletter_id):
        """Delete a one-time send by its numeric id, with its content, settings and metrics.

        Deleting an in-app one-time send also cancels its undelivered messages. Returns
        ``None``: the API answers 204 No Content.
        """
        self.send_request("DELETE", self._newsletter_url(newsletter_id))

    def send_newsletter(self, newsletter_id, options=None):
        """Send a draft one-time send now and return it (``{"newsletter": {...}}``).

        It goes to real people: the audience set when it was created. ``options`` is
        an optional dict of send settings, sent as given, like
        ``{"rate_limit_email_rate": 1000, "rate_limit_time_period": 3600}`` or
        ``{"expires_after": 21600}``; without it the request body is ``{}``.

        * ``rate_limit_email_rate`` and ``rate_limit_time_period`` (``60``, ``3600`` or
          ``86400`` seconds), set together: at most that many messages per period, on
          any channel. ``rate_limit_spread``: ``True`` to spread them evenly across
          each period.
        * ``expires_after``: seconds from the start of the send after which
          Customer.io stops delivering it, up to 2592000 (30 days), or ``0`` for no
          expiry.

        The API answers 400 when the one-time send has already been sent.
        """
        if options is None:
            options = {}
        elif not isinstance(options, dict):
            raise CustomerIOException("options must be a dict")
        url = self._newsletter_url(newsletter_id) + "/send"
        resp = self.send_request("POST", url, options)
        return resp.json()

    def schedule_newsletter(self, newsletter_id, options):
        """Schedule a draft one-time send, or move its scheduled time, and return it.

        The response is ``{"newsletter": {...}}``, with ``send_state`` and
        ``scheduled_at``. At that time it goes to real people: the audience set when
        it was created. ``options`` is a dict sent as given, like
        ``{"scheduled_at": 1719849600, "timezone": "America/New_York"}``:

        * ``scheduled_at``: an integer Unix timestamp in the future, required. ``0``
          deschedules the one-time send.
        * ``timezone``: an IANA timezone name, required when ``scheduled_at`` is
          greater than ``0``.
        * ``tz_match_enabled``: ``True`` to send at the same local time in each
          recipient's timezone.
        * ``expires_after`` (measured from the scheduled time) and the rate limit
          settings :meth:`send_newsletter` takes.

        A missing or non-integer ``scheduled_at``, or a missing ``timezone`` with a
        ``scheduled_at`` greater than ``0``, raises :class:`CustomerIOException` before
        anything is sent. The API answers 400 when the one-time send has already been
        sent, or when descheduling one that isn't scheduled.
        """
        if not isinstance(options, dict):
            raise CustomerIOException("options must be a dict")
        scheduled_at = options.get("scheduled_at")
        if scheduled_at is None:
            raise CustomerIOException("scheduled_at is required")
        if not isinstance(scheduled_at, int) or isinstance(scheduled_at, bool):
            raise CustomerIOException("scheduled_at must be an integer")
        timezone = options.get("timezone")
        if scheduled_at > 0 and (not isinstance(timezone, str) or timezone == ""):
            raise CustomerIOException("timezone is required")
        url = self._newsletter_url(newsletter_id) + "/schedule"
        resp = self.send_request("POST", url, options)
        return resp.json()

    def activate_newsletter(self, newsletter_id):
        """Activate a repeatable send so you can trigger it, and return it.

        A repeatable send is called a newsletter in the API. Create it with
        :meth:`create_newsletter` and ``"trigger_mode": "api"`` first, then activate
        it, then send it with :meth:`trigger_newsletter`. The request has no body.
        The response is ``{"newsletter": {...}}``, with
        ``trigger_activated_at`` set to the Unix timestamp of the activation.

        The repeatable send needs a valid channel, at least one template and a
        sender. The API answers 400, raised as :class:`CustomerIOException`, when it
        is already active ("This newsletter is already activated"), canceled, not
        created with ``"trigger_mode": "api"``, missing one of those, or uses a
        setting repeatable sends do not support; 402 when the Flex wallet cannot pay
        for it; and 404 when it does not exist.
        """
        url = self._newsletter_url(newsletter_id) + "/activate"
        resp = self.send_request("POST", url)
        return resp.json()

    def trigger_newsletter(self, newsletter_id, request=None):
        """Trigger a repeatable send and return the trigger (``{"id": ...}``).

        A repeatable send is called a newsletter in the API. It must be active, and
        you can't trigger it while it is paused: the API answers 400 otherwise.
        ``request`` is a :class:`TriggerNewsletterRequest` or a dict with the same
        keys, sent as the request body. Leave it out, or give no audience, to send to
        the people who match the conditions you set on the repeatable send; the API
        answers 422 when it has none. Give at most one of ``recipients``, ``ids``,
        ``emails``, ``phones``, ``per_user_data`` and ``data_file_url``; more than one
        raises :class:`CustomerIOException` before anything is sent. The returned
        ``id`` is the trigger id for :meth:`cancel_newsletter_trigger`.

        The API accepts one trigger request every 10 seconds, across the repeatable
        sends and broadcasts in your workspace, and answers 429 to the next one. It
        also answers 429 while the repeatable send has 5 unfinished triggers, and 422
        when the repeatable send uses the Daily ramp rate limit.
        """
        if request is None:
            request = {}
        elif isinstance(request, TriggerNewsletterRequest):
            request = request._to_dict()
        elif not isinstance(request, dict):
            raise CustomerIOException("request must be a dict or a TriggerNewsletterRequest")
        audience = [
            field for field in TRIGGER_NEWSLETTER_AUDIENCE_FIELDS if request.get(field) is not None
        ]
        if len(audience) > 1:
            raise CustomerIOException(
                "only one of " + ", ".join(TRIGGER_NEWSLETTER_AUDIENCE_FIELDS) + " can be given"
            )
        url = self._newsletter_url(newsletter_id) + "/triggers"
        resp = self.send_request("POST", url, request)
        return resp.json()

    def cancel_newsletter_trigger(self, newsletter_id, trigger_id):
        """Cancel a trigger you sent to a repeatable send (a newsletter in the API).

        Returns ``{"id": ..., "cancelled_at": ...}``, the trigger id and the Unix
        timestamp in seconds when it was canceled. ``trigger_id`` is the ``id`` that
        :meth:`trigger_newsletter` returned. A trigger that has not started never
        sends, and one that is sending with a rate limit stops at its next batch.
        Cancelling a trigger that is already canceled succeeds and returns the time of
        the first cancel. The API answers 404, raised as :class:`CustomerIOException`,
        when the trigger does not exist for this repeatable send, and 409 when it
        already ended or expired or is sending without a rate limit.
        """
        # The newsletter id is checked first, so a missing one is reported as such.
        newsletter_url = self._newsletter_url(newsletter_id)
        trigger = _path_segment("trigger_id", trigger_id)
        url = f"{newsletter_url}/triggers/{trigger}/cancel"
        resp = self.send_request("POST", url)
        return resp.json()

    def _newsletter_url(self, newsletter_id):
        return f"{self.url}/v1/newsletters/{_path_segment('newsletter_id', newsletter_id)}"

    def _newsletter_content_url(self, newsletter_id, content_id):
        content = _path_segment("content_id", content_id)
        return f"{self._newsletter_url(newsletter_id)}/contents/{content}"

    def _newsletter_language_url(self, newsletter_id, language):
        if language is None:
            raise CustomerIOException("language is required")
        language_segment = quote(str(language), safe="")
        return f"{self._newsletter_url(newsletter_id)}/language/{language_segment}"

    def _newsletter_test_group_url(self, newsletter_id, test_group_id):
        test_group = _path_segment("test_group_id", test_group_id)
        return f"{self._newsletter_url(newsletter_id)}/test_group/{test_group}"

    def _newsletter_test_group_language_url(self, newsletter_id, test_group_id, language):
        if language is None:
            raise CustomerIOException("language is required")
        language_segment = quote(str(language), safe="")
        test_group_url = self._newsletter_test_group_url(newsletter_id, test_group_id)
        return f"{test_group_url}/language/{language_segment}"

    def list_collections(self):
        """Return the collections in the workspace (``{"collections": [...]}``).

        Collections are tables of data, like a product catalog, that messages can
        use. Each one has its numeric ``id``, ``name`` and ``schema``; read its rows
        with :meth:`get_collection_content`. ``collections`` is ``None`` when there
        are none.
        """
        resp = self.send_request("GET", self.url + "/v1/collections")
        return resp.json()

    def get_collection(self, collection_id):
        """Return a collection by its numeric id (``{"collection": {...}}``).

        The response has the collection's ``name`` and ``schema``, without its rows.
        """
        resp = self.send_request("GET", self._collection_url(collection_id))
        return resp.json()

    def get_collection_content(self, collection_id, *, keys=None, cursor=None, limit=None):
        """Return a collection's rows as ``{"rows": [...], "next_cursor": "..."}``.

        All options are optional and keyword-only:

        * ``keys``: a non-empty list of the keys (strings) of the rows to read, for a
          collection with a key field. Rows come back in the order of ``keys``, and
          keys that match no row are left out. With ``keys`` the API ignores
          ``cursor`` and ``limit``: a read by key returns every matching row in one
          response, with no ``next_cursor``. Each key is sent as its own ``keys``
          query parameter, so a key may hold a comma when you pass more than one; a
          single key holding a comma is read by the API as a comma-separated list of
          keys.
        * ``limit``: the most rows in a page, 1 to 1000 (the API's default). A page
          holds up to 4 MB of rows, so it can hold fewer.
        * ``cursor``: the ``next_cursor`` from the previous page; leave it out to
          read the first page.

        ``next_cursor`` is absent on the last page and on reads by key. The API
        answers 409 when the collection's rows were replaced since the cursor was
        read; start again without one.

        Without options it reads the whole collection, which the API answers as JSON
        Lines, one row per line, not as one JSON document. This method parses those
        lines and returns them in the same shape, ``{"rows": [...]}`` without
        ``next_cursor``, so ``rows`` is ``[]`` for a collection with no rows. The API
        answers 400 when the collection is too large to read whole; page through it
        with ``limit`` and ``cursor`` instead.

        An empty ``keys`` list, or a key that isn't a non-empty string, raises
        :class:`CustomerIOException` before anything is sent: leaving ``keys`` out
        reads the whole collection instead of no rows.
        """
        url = self._collection_url(collection_id) + "/content"
        if keys is not None and (
            not isinstance(keys, (list, tuple))
            or not keys
            or not all(isinstance(key, str) and key != "" for key in keys)
        ):
            raise CustomerIOException("keys must be a non-empty list of non-empty strings")
        query = _query_string({"cursor": cursor, "limit": limit})
        if keys is not None:
            keys_query = urlencode([("keys", key) for key in keys])
            query = f"?{keys_query}&{query[1:]}" if query else f"?{keys_query}"
        resp = self.send_request("GET", url + query)
        if query:
            return resp.json()
        return {"rows": _json_lines(resp.content)}

    def get_collection_write(self, collection_id, write_id):
        """Return the result of a write to a collection (``{"write": {...}}``).

        ``write_id`` is the write's ``id``, a string, as returned when the write was
        submitted. The result has the write's ``state`` and, when it failed, why.
        Each result is kept for 24 hours; the API answers 404 after that, or for an
        id it doesn't know.
        """
        write_segment = _path_segment("write_id", write_id)
        url = f"{self._collection_url(collection_id)}/writes/{write_segment}"
        resp = self.send_request("GET", url)
        return resp.json()

    def get_collection_sync(self, collection_id):
        """Return a collection's sync from a collection source (``{"sync": {...}}``).

        The sync includes the last file loaded and the last error. The API answers
        404 when the collection has no sync.
        """
        resp = self.send_request("GET", self._collection_url(collection_id) + "/sync")
        return resp.json()

    def get_collection_sync_rejects(self, collection_id, *, cursor=None, limit=None):
        """Return the rows of a collection's synced files that couldn't be loaded.

        The response is ``{"rejects": [...], "next_cursor": "..."}``, sorted by file
        and then by row, with ``next_cursor`` absent on the last page. Rejected rows
        are kept for 90 days. Both options are optional and keyword-only: ``cursor``
        is the ``next_cursor`` from the previous page, and ``limit`` is the most rows
        in a page, 1 to 1000 (default 100). The API answers 404 when the collection
        has no sync.
        """
        query = _query_string({"cursor": cursor, "limit": limit})
        url = self._collection_url(collection_id) + "/sync/rejects" + query
        resp = self.send_request("GET", url)
        return resp.json()

    def list_collection_sources(self):
        """Return the collection sources in the workspace (``{"sources": [...]}``).

        A source is a cloud storage bucket connected to load collection rows from. A
        source's credentials are never returned.
        """
        resp = self.send_request("GET", self.url + "/v1/collections/sources")
        return resp.json()

    def get_collection_source(self, source_id):
        """Return a collection source by its ``id``, a string (``{"source": {...}}``).

        The source comes without its credentials. The API answers 404 when the
        workspace has no source with that id.
        """
        source_segment = _path_segment("source_id", source_id)
        resp = self.send_request("GET", f"{self.url}/v1/collections/sources/{source_segment}")
        return resp.json()

    def create_collection(self, collection):
        """Create a collection and return it (``{"collection": {...}}``).

        ``collection`` is a dict sent as given, like ``{"name": "products", "data":
        [{"sku": "A-100", "price": 19}], "key_field": "sku"}``. The new collection's
        numeric ``id`` is in the response.

        * ``name``: the name messages use to reference the collection; a non-empty
          string, required.
        * The rows, either ``data``, a list of row dicts, or ``url``, the URL of a CSV
          or JSON file of rows, not both.
        * ``key_field``: the field that holds each row's unique key, like ``"sku"``;
          a collection needs one to write, delete or read rows by key.
        * ``delete_field``: a field that marks a row for deletion, like
          ``"deleted"``; it can't be the same as ``key_field``.

        A collection sent in a request can be up to 10 MB. Only ``name`` is checked
        before sending; the API refuses the rest with the reason.
        """
        if not isinstance(collection, dict):
            raise CustomerIOException("collection must be a dict")
        name = collection.get("name")
        if not isinstance(name, str) or name == "":
            raise CustomerIOException("name is required")
        resp = self.send_request("POST", self.url + "/v1/collections", collection)
        return resp.json()

    def update_collection(self, collection_id, updates):
        """Update a collection by its numeric id and return it (``{"collection": {...}}``).

        ``updates`` is a dict of the fields to change, sent as given; it takes the
        fields :meth:`create_collection` takes. ``name`` renames the collection, and
        ``data`` or ``url`` replaces all of its rows. ``key_field`` or
        ``delete_field`` sent without ``data`` or ``url`` changes only that field,
        and an empty string removes it.

        A change to ``key_field`` or ``delete_field`` is queued: the API answers 202
        with ``{"collection": {...}, "write": {"id": ..., "state": "queued"}}``, the
        collection as it was before the change, and :meth:`get_collection_write`
        reads the result. Sending a field that's already set answers 200. Either
        response is returned as the API's JSON dict. Renaming a collection that
        messages reference by name makes those references come back empty.
        """
        if not isinstance(updates, dict):
            raise CustomerIOException("updates must be a dict")
        resp = self.send_request("PUT", self._collection_url(collection_id), updates)
        return resp.json()

    def delete_collection(self, collection_id):
        """Delete a collection and its rows by its numeric id.

        The API refuses (422) to delete a collection that an automation or broadcast
        queries, even an archived one. Returns ``None``: the API answers 204 No
        Content.
        """
        self.send_request("DELETE", self._collection_url(collection_id))

    def update_collection_content(self, collection_id, content):
        """Replace all of a collection's rows and return it (``{"collection": {...}}``).

        ``content`` is a list of row dicts, sent as a JSON array, like
        ``[{"sku": "A-100", "price": 19}]``; include every row to keep. The response
        has the collection's updated ``schema``. A replace that doesn't finish in time
        is queued: the API answers 202 with
        ``{"collection": {...}, "write": {"id": ..., "state": ...}}``, returned as
        given, and :meth:`get_collection_write` reads the result. A ``content`` that
        isn't a list raises :class:`CustomerIOException` before anything is sent.
        """
        if not isinstance(content, list):
            raise CustomerIOException("content must be a list")
        url = self._collection_url(collection_id) + "/content"
        resp = self._send_json("PUT", url, content, self._sanitize_value)
        return resp.json()

    def submit_collection_write(self, collection_id, write):
        """Add, update or delete rows by key, without replacing the whole collection.

        The collection needs a key field. ``write`` is a dict sent as given, with the
        rows in one of three ways:

        * ``data``: a list of row dicts, each holding the key field.
        * ``url``: the ``http`` or ``https`` URL of a CSV or JSON file of rows.
        * ``source_id`` and ``path``: a file in a collection source, its path
          relative to the source's ``prefix``.

        A row whose key exists replaces that row, and a new key adds one. A row that
        sets the collection's delete field to ``True`` deletes the row with its key.
        The API queues the write and answers 202 with ``{"write": {"id": ...,
        "state": "queued"}}``; :meth:`get_collection_write` reads the result. It
        answers 422 when it can't queue the write.
        """
        if not isinstance(write, dict):
            raise CustomerIOException("write must be a dict")
        url = self._collection_url(collection_id) + "/writes"
        resp = self.send_request("POST", url, write)
        return resp.json()

    def set_collection_sync(self, collection_id, sync):
        """Make a collection load new or changed files from a collection source folder.

        Rows are saved and deleted by key, as with :meth:`submit_collection_write`, so
        the collection needs a key field. ``sync`` is a dict sent as given, like
        ``{"source_id": "...", "prefix": "daily/", "poll_hours": 1}``:

        * ``source_id``: the ``id`` of the source to read files from; a non-empty
          string, required.
        * ``prefix``: the folder to watch, relative to the source's own ``prefix``;
          leave it out to watch every file the source can read.
        * ``poll_hours``: how often the folder is checked, in hours, 1 to 24
          (default 1).

        A collection has one sync, and sending it again replaces it: changing only
        ``poll_hours`` keeps its place, and a different source or ``prefix`` starts
        over from the first file. Returns ``{"sync": {...}}``. The API answers 422
        when the collection has no key field or the source doesn't exist.
        """
        if not isinstance(sync, dict):
            raise CustomerIOException("sync must be a dict")
        source_id = sync.get("source_id")
        if not isinstance(source_id, str) or source_id == "":
            raise CustomerIOException("source_id is required")
        url = self._collection_url(collection_id) + "/sync"
        resp = self.send_request("PUT", url, sync)
        return resp.json()

    def poll_collection_sync(self, collection_id):
        """Check a collection's sync folder for new or changed files now.

        The request has no body. If a check is already running, another doesn't
        start. The API answers 202 before the check finishes, and 404 when the
        collection has no sync; :meth:`get_collection_sync` shows the result. Returns
        the API's JSON as a dict.
        """
        url = self._collection_url(collection_id) + "/sync/poll"
        resp = self.send_request("POST", url)
        return resp.json()

    def delete_collection_sync(self, collection_id):
        """Stop a collection's sync and delete its rejected rows.

        Rows the sync already loaded stay in the collection. The API answers 404 when
        the collection has no sync. Returns ``None``: the API answers 204 No Content.
        """
        self.send_request("DELETE", self._collection_url(collection_id) + "/sync")

    def create_collection_source(self, source):
        """Connect a cloud storage bucket as a collection source and return it.

        ``source`` is a dict sent as given:

        * ``name``: a name for the source; a non-empty string, required.
        * ``provider``: ``"s3"``, ``"gcs"`` or ``"azure"``.
        * ``bucket``: the S3 or Cloud Storage bucket. An ``"azure"`` source takes its
          container from the SAS URL instead.
        * ``prefix``: a folder in the bucket; only files in it are read.
        * ``region``: the bucket's AWS region (``"s3"`` only).
        * ``credentials``: a dict, with ``access_key_id`` and ``secret_access_key``
          for ``"s3"``, ``service_account_key`` (the JSON key file, as a string) for
          ``"gcs"``, or ``sas_url`` (a container SAS URL that grants read and list)
          for ``"azure"``.

        Before saving the source, the API lists the bucket and reads the first file
        under ``prefix``, and answers 422 when it can't. The response is
        ``{"source": {...}}``, with the new source's ``id`` and without the
        credentials. A missing ``name``, ``provider`` or ``credentials`` raises
        :class:`CustomerIOException` before anything is sent.
        """
        if not isinstance(source, dict):
            raise CustomerIOException("source must be a dict")
        name = source.get("name")
        if not isinstance(name, str) or name == "":
            raise CustomerIOException("name is required")
        provider = source.get("provider")
        if not isinstance(provider, str) or provider.strip() == "":
            raise CustomerIOException(_SOURCE_PROVIDER_MESSAGE)
        if not source.get("credentials"):
            raise CustomerIOException(
                _SOURCE_CREDENTIALS_MESSAGES.get(provider.strip().lower(), _SOURCE_PROVIDER_MESSAGE)
            )
        resp = self.send_request("POST", self.url + "/v1/collections/sources", source)
        return resp.json()

    def check_collection_source(self, source_id):
        """Check that a collection source's credentials can still read its bucket.

        ``source_id`` is the source's ``id``, a string. The request has no body, and
        the check is the one run when the source was connected. Returns
        ``{"readable": True}``; the API answers 422 when the bucket can't be read.
        """
        source_segment = _path_segment("source_id", source_id)
        url = f"{self.url}/v1/collections/sources/{source_segment}/check"
        resp = self.send_request("POST", url)
        return resp.json()

    def delete_collection_source(self, source_id):
        """Delete a collection source by its ``id``, a string.

        Collections already written from it keep their rows. A write queued before
        the delete fails, and a sync that reads from it stops with the ``state``
        ``"failed"``. Returns ``None``: the API answers 204 No Content.
        """
        source_segment = _path_segment("source_id", source_id)
        self.send_request("DELETE", f"{self.url}/v1/collections/sources/{source_segment}")

    def _collection_url(self, collection_id):
        return f"{self.url}/v1/collections/{_path_segment('collection_id', collection_id)}"

    def list_assets(
        self, *, parent_folder_id=None, direct_descendants_only=None, page=None, limit=None
    ):
        """Return a page of the workspace's file assets (``{"assets": [...], "meta": {...}}``).

        Assets are the images and PDFs in the workspace's asset library. Each asset
        has its numeric ``id``, ``name``, ``parent_folder_id`` (``None`` at the root),
        ``path`` (the URL the file is served from), ``size`` in bytes and
        ``created`` and ``updated`` Unix timestamps. ``meta`` has the ``pagination``
        (``page``, ``limit``, ``total``) and the ``filters`` applied.

        The options are keyword-only, left out of the request when ``None``:

        * ``parent_folder_id``: only the assets in this folder and its subfolders;
          ``0`` or ``None`` lists every asset.
        * ``direct_descendants_only``: ``True`` lists only the assets directly in
          the folder (at the root when there's no ``parent_folder_id``).
        * ``page``: the page to read, from 1 (the default).
        * ``limit``: assets per page, 1 to 10000; the default is 1000.
        """
        query = _query_string(
            {
                "parent_folder_id": parent_folder_id,
                "direct_descendants_only": direct_descendants_only,
                "page": page,
                "limit": limit,
            }
        )
        resp = self.send_request("GET", f"{self.url}/v1/assets{query}")
        return resp.json()

    def get_asset(self, asset_id):
        """Return the file asset with the given numeric id (``{"asset": {...}}``).

        The API answers 404 when the id is a folder's.
        """
        resp = self.send_request("GET", self._asset_url(asset_id))
        return resp.json()

    def create_asset(self, data, filename, *, content_type=None, name=None, parent_folder_id=None):
        """Upload a file to the asset library and return it (``{"asset": {...}}``).

        The file is sent as ``multipart/form-data``. The API accepts images
        (``image/bmp``, ``image/jpeg``, ``image/jpg``, ``image/png``, ``image/gif``)
        and ``application/pdf``, up to 2 MB, and images up to 4096px on a side.

        * ``data``: the file's contents, as ``bytes`` or a file opened in binary
          mode; required.
        * ``filename``: the file's name, like ``"banner.png"``; required. It is the
          asset's ``name`` unless ``name`` is set.
        * ``content_type``: the file's MIME type. When ``None``, it comes from the
          extension of ``filename`` for the accepted types (``.bmp``, ``.jpg``,
          ``.jpeg``, ``.png``, ``.gif``, ``.pdf``); for any other extension the
          part is sent without a type.
        * ``name``: the asset's name, when it should differ from ``filename``.
        * ``parent_folder_id``: the folder to put the asset in; ``None`` or ``0``
          puts it at the root.

        The API answers 409 when the folder already has an asset with that name. A
        ``data`` of ``None`` or a missing ``filename`` raises
        :class:`CustomerIOException` before anything is sent.
        """
        if data is None:
            raise CustomerIOException("data is required")
        if not isinstance(filename, str) or filename == "":
            raise CustomerIOException("filename is required")
        content_type = content_type or _asset_content_type(filename)
        file_part = (filename, data, content_type) if content_type else (filename, data)
        fields = {}
        if name is not None:
            fields["name"] = name
        if parent_folder_id is not None:
            fields["parent_folder_id"] = str(parent_folder_id)
        resp = self._send_multipart(
            "POST", self.url + "/v1/assets/files", fields, {"file": file_part}
        )
        return resp.json()

    def update_asset(self, asset_id, updates):
        """Rename a file asset or move it to another folder.

        ``updates`` is a dict sent as given, with ``name``, ``parent_folder_id`` or
        both; at least one is required. A ``parent_folder_id`` of ``None`` moves the
        asset to the root. The file itself can't be changed.
        Returns ``None``: the API answers 204 No Content.
        """
        if not isinstance(updates, dict):
            raise CustomerIOException("updates must be a dict")
        self.send_request("PUT", self._asset_url(asset_id), updates)

    def delete_asset(self, asset_id):
        """Delete a file asset by its numeric id.

        An asset that is in use can't be deleted. Returns ``None``: the API answers
        204 No Content.
        """
        self.send_request("DELETE", self._asset_url(asset_id))

    def list_asset_folders(
        self, *, parent_folder_id=None, direct_descendants_only=None, page=None, limit=None
    ):
        """Return a page of the asset library's folders (``{"folders": [...], "meta": {...}}``).

        Each folder has its numeric ``id``, ``name``, ``parent_folder_id``
        (``None`` at the root) and ``created`` and ``updated`` Unix timestamps.
        Takes the keyword-only options :meth:`list_assets` takes, applied to folders.
        """
        query = _query_string(
            {
                "parent_folder_id": parent_folder_id,
                "direct_descendants_only": direct_descendants_only,
                "page": page,
                "limit": limit,
            }
        )
        resp = self.send_request("GET", f"{self.url}/v1/assets/folders{query}")
        return resp.json()

    def get_asset_folder(self, folder_id):
        """Return the asset folder with the given numeric id (``{"folder": {...}}``)."""
        resp = self.send_request("GET", self._asset_folder_url(folder_id))
        return resp.json()

    def create_asset_folder(self, folder):
        """Create an asset folder and return it (``{"folder": {...}}``).

        ``folder`` is a dict sent as given: ``name``, a non-empty string, required,
        and ``parent_folder_id``, the folder to create it in (``None`` or ``0`` for
        the root). Folder names are unique within a parent folder; the API answers
        409 for a name that's taken.
        """
        if not isinstance(folder, dict):
            raise CustomerIOException("folder must be a dict")
        name = folder.get("name")
        if not isinstance(name, str) or name == "":
            raise CustomerIOException("name is required")
        resp = self.send_request("POST", self.url + "/v1/assets/folders", folder)
        return resp.json()

    def update_asset_folder(self, folder_id, updates):
        """Rename an asset folder or move it into another folder.

        ``updates`` is a dict sent as given, with ``name``, ``parent_folder_id`` or
        both; at least one is required. A ``parent_folder_id`` of ``None`` moves the
        folder to the root; it can't be the folder itself or one
        of its subfolders. Returns ``None``: the API answers 204 No Content.
        """
        if not isinstance(updates, dict):
            raise CustomerIOException("updates must be a dict")
        self.send_request("PUT", self._asset_folder_url(folder_id), updates)

    def delete_asset_folder(self, folder_id):
        """Delete an empty asset folder by its numeric id.

        A folder that still holds files or folders can't be deleted. Returns
        ``None``.
        """
        self.send_request("DELETE", self._asset_folder_url(folder_id))

    def _asset_url(self, asset_id):
        return f"{self.url}/v1/assets/files/{_path_segment('asset_id', asset_id)}"

    def _asset_folder_url(self, folder_id):
        return f"{self.url}/v1/assets/folders/{_path_segment('folder_id', folder_id)}"

    def list_sender_identities(self, *, start=None, limit=None, sort=None, hidden=None):
        """Return a page of the workspace's senders (``{"sender_identities": [...], "next": ...}``).

        Senders are who messages are "from". Each has its numeric ``id``, ``name``,
        ``email``, ``address`` (``name <email>``), ``template_type`` (``"email"`` or
        ``"phone"``), ``phone`` (for SMS senders), ``auto_generated``, ``hidden`` and
        ``deduplicate_id``.

        The options are keyword-only, left out of the request when ``None``:

        * ``start``: the ``next`` cursor from a previous page.
        * ``limit``: senders per page, up to 100; the default is 10.
        * ``sort``: ``"asc"`` (the default) or ``"desc"``, by ``id``.
        * ``hidden``: a filter, not an "include hidden" switch. ``True`` returns only
          the hidden senders, ``False`` only the ones that aren't hidden, and
          ``None`` returns both.

        ``next`` is set on every page that has senders, the last one too, so paging
        ends on a page with no senders.
        """
        query = _query_string({"start": start, "limit": limit, "sort": sort, "hidden": hidden})
        resp = self.send_request("GET", f"{self.url}/v1/sender_identities{query}")
        return resp.json()

    def get_sender_identity(self, sender_id):
        """Return the sender with the given numeric id (``{"sender_identity": {...}}``).

        The sender has the fields :meth:`list_sender_identities` describes. The API
        answers 404 for an unknown id, raised as :class:`CustomerIOException` with
        ``status_code`` 404.
        """
        resp = self.send_request("GET", self._sender_identity_url(sender_id))
        return resp.json()

    def get_sender_identity_used_by(self, sender_id):
        """Return what uses a sender, as lists of ids.

        The response is ``{"campaigns": [...], "sent_newsletters": [...],
        "draft_newsletters": [...]}``:

        * ``campaigns``: one id for each campaign (automation) or API-triggered
          broadcast message that uses the sender. These ids identify the message,
          not the campaign, and they aren't action ids either.
        * ``sent_newsletters`` and ``draft_newsletters``: the content ids of the
          variants of sent and draft one-time sends that use the sender (a one-time
          send's ``content_ids``, the ``id`` of each item
          :meth:`get_newsletter_contents` returns), not newsletter ids.

        A list with nothing in it may be ``None`` (JSON ``null``) rather than empty.
        The API answers 404 both for an unknown sender and for a sender that nothing
        uses, raised as :class:`CustomerIOException` with ``status_code`` 404.
        """
        resp = self.send_request("GET", self._sender_identity_url(sender_id) + "/used_by")
        return resp.json()

    def _sender_identity_url(self, sender_id):
        return f"{self.url}/v1/sender_identities/{_path_segment('sender_id', sender_id)}"

    def list_subscription_topics(self):
        """Return the workspace's subscription topics (``{"topics": [...]}``).

        Topics are the kinds of message people can opt in to or out of on their
        subscription center. Each topic has its numeric ``id`` (ids count up from 1),
        ``identifier`` (the topic's key, ``"topic_<id>"``), ``name``,
        ``description`` and ``subscribed_by_default`` (``True`` when people are opted
        in by default, ``False`` when they are opted out until they opt in).

        The list is empty when the workspace has no topics.
        """
        resp = self.send_request("GET", f"{self.url}/v1/subscription_topics")
        return resp.json()

    def list_subscription_channels(self):
        """Return the channels on the workspace's subscription center (``{"channels": [...]}``).

        Channels are the delivery methods (email, SMS, push and so on) people can
        subscribe to or unsubscribe from. Each channel has its numeric ``id``,
        ``type`` (such as ``"email"``, ``"twilio"`` for SMS, ``"push"``,
        ``"web_push"`` for web browsers, ``"in_app"``, ``"inbox"`` or
        ``"whatsapp"``), ``name``, ``description`` and ``subscribed_by_default``
        (``True`` when people are subscribed by default, ``False`` when they are
        unsubscribed until they opt in).

        The list is empty when the subscription center has no channel options set up.
        """
        resp = self.send_request("GET", f"{self.url}/v1/subscription_channels")
        return resp.json()

    def get_subscription_center_token(self, customer_id):
        """Return a signed link to a person's standalone subscription center page.

        The response is ``{"token": ..., "url": ...}``: ``url`` is the full link to
        the page where the person manages their subscription preferences, ready to
        use, and ``token`` is the signed token in it. Both are valid for 24 hours. To
        use a custom link tracking domain, link to
        ``https://<your-tracking-domain>/u/i/<token>``, optionally followed by
        ``/<language-code>``.

        ``customer_id`` is the person's id (their ``id`` attribute) or their
        ``cio_id`` without a ``cio_`` prefix. The API answers 400 when it matches
        nobody in the workspace, raised as :class:`CustomerIOException` with
        ``status_code`` 400. The API doesn't look people up by email address or by a
        ``cio_``-prefixed ``cio_id``: those get the same 400.
        """
        url = f"{self.url}/v1/subscription_center/{_path_segment('customer_id', customer_id)}/token"
        resp = self.send_request("GET", url)
        return resp.json()

    def list_ip_addresses(self):
        """Return the IP addresses Customer.io sends from (``{"ip_addresses": [...]}``), for allowlisting.

        Each item is an IP address as a plain string, such as ``"35.188.196.183"``.
        The call takes no parameters.
        """
        resp = self.send_request("GET", f"{self.url}/v1/info/ip_addresses")
        return resp.json()

    def search_suppression(self, email):
        """Look up whether, and why, the email service provider (ESP) suppressed an address.

        The address is checked against the bounces and spam reports on all of the
        workspace's sending domains. A match returns ``{"category": ...,
        "suppressions": [...]}``, ``category`` being ``"bounces"`` or
        ``"spam_reports"``; each suppression has its ``created`` Unix timestamp,
        ``email``, ``reason`` and ``status``. When the address isn't suppressed,
        ``suppressions`` is ``None`` and there is no ``category``.
        """
        url = f"{self.url}/v1/esp/search_suppression/{_path_segment('email', email)}"
        resp = self.send_request("GET", url)
        return resp.json()

    def list_suppressions(self, suppression_type, *, limit=None, offset=None, domain=None):
        """Return the addresses the ESP suppressed for one reason (``{"category": ..., "suppressions": [...]}``).

        ``suppression_type`` is ``"bounces"``, ``"spam_reports"``, ``"blocks"`` or
        ``"invalid_emails"``; only ``"bounces"`` and ``"spam_reports"`` return
        addresses. Each suppression has the fields :meth:`search_suppression`
        describes. When nothing matches, ``suppressions`` is ``None`` and there is no
        ``category``.

        The options are keyword-only, left out of the request when ``None``:

        * ``limit``: addresses per request, up to 1000; the default is 100.
        * ``offset``: the number of addresses to skip, to read past the first page.
        * ``domain``: only the addresses suppressed on this sending domain.

        An address can be suppressed on more than one sending domain, so with several
        domains, read one at a time with ``domain``. For a large list,
        :meth:`list_domain_suppressions` is faster.
        """
        query = _query_string({"limit": limit, "offset": offset, "domain": domain})
        resp = self.send_request("GET", self._suppression_url(suppression_type) + query)
        return resp.json()

    def list_domain_suppressions(
        self, domain, suppression_type, *, limit=None, email=None, start=None
    ):
        """Return a page of the addresses the ESP suppressed for one reason on one sending domain.

        The response is ``{"category": ..., "suppressions": [...], "next": ...}``.
        ``suppression_type`` is ``"bounces"`` or ``"spam_reports"``. Each suppression
        has the fields :meth:`search_suppression` describes. A domain with no such
        addresses returns an empty ``suppressions`` list, with no ``category`` or
        ``next``.

        The options are keyword-only, left out of the request when ``None``:

        * ``limit``: addresses per page, up to 1000; the default is 100.
        * ``email``: only this address; at most one result, and no paging.
        * ``start``: the ``next`` value from the previous page. A page with no
          addresses, or no ``next``, is the end.

        The API answers 400 for another ``suppression_type`` and 404 for a domain that
        isn't one of the workspace's sending domains, raised as
        :class:`CustomerIOException` with that ``status_code``.
        """
        url = (
            f"{self.url}/v1/esp/domains/{_path_segment('domain', domain)}/suppression/"
            f"{_path_segment('suppression_type', suppression_type)}"
        )
        query = _query_string({"limit": limit, "email": email, "start": start})
        resp = self.send_request("GET", url + query)
        return resp.json()

    def create_suppression(self, suppression_type, email):
        """Suppress an address at the ESP, on every sending domain, and return ``{}``.

        ``suppression_type`` is ``"bounces"`` or ``"spam_reports"``; the API answers 400,
        raised as :class:`CustomerIOException`, for another type. The address is
        suppressed only at the ESP, not in Customer.io: the person stays in the
        workspace, but the ESP blocks email to the address.
        """
        resp = self.send_request("POST", self._suppressed_address_url(suppression_type, email))
        return resp.json()

    def delete_suppression(self, suppression_type, email):
        """Remove an address from one of the ESP's suppression lists.

        ``suppression_type`` is ``"bounces"`` or ``"spam_reports"``; the API answers 400,
        raised as :class:`CustomerIOException`, for another type. Removing an address
        that isn't on the list succeeds too. Returns ``None``: the API answers 204 No
        Content.
        """
        self.send_request("DELETE", self._suppressed_address_url(suppression_type, email))

    def _suppression_url(self, suppression_type):
        return (
            f"{self.url}/v1/esp/suppression/{_path_segment('suppression_type', suppression_type)}"
        )

    def _suppressed_address_url(self, suppression_type, email):
        return f"{self._suppression_url(suppression_type)}/{_path_segment('email', email)}"

    def batch_update_attributes(self, attributes):
        """Add attributes to the data index, or update the ones it has, up to 100 at a time.

        ``attributes`` is a non-empty list of dicts, sent as given as
        ``{"attributes": [...]}``:

        * ``name``: the attribute's name; required.
        * ``description``: what the attribute means, up to 255 characters; optional.
          It helps Customer.io's AI tools understand your data.
        * ``privacy_level``: ``0`` (not sensitive) or ``1`` (sensitive); optional. Only
          accounts with sensitive attributes, a Premium plan feature, can set it; for
          other accounts the API refuses it.

        A call adds the names the data index doesn't have yet and updates the ones it
        has. A new attribute shows in the Data Index once a person has it. This
        describes attributes; to set them on people, use the Track or Pipelines API.

        The API answers 422, raised as :class:`CustomerIOException` with that
        ``status_code``, for more than 100 items, an item without a ``name``, a
        ``description`` over 255 characters or a refused ``privacy_level``. An
        ``attributes`` that isn't a non-empty list of dicts raises
        :class:`CustomerIOException` before anything is sent. Returns ``None``: the API
        answers 204 No Content.
        """
        self._batch_update_data_index("attributes", attributes)

    def batch_update_events(self, events):
        """Add events to the data index, or update the ones it has, up to 100 at a time.

        ``events`` is a non-empty list of dicts, sent as given as ``{"events": [...]}``:

        * ``name``: the event's name; required.
        * ``description``: what the event means, up to 255 characters; optional. It
          helps Customer.io's AI tools understand your data.

        A call adds the names the data index doesn't have yet and updates the ones it
        has. A new event shows in the Data Index once a person has performed it. This
        describes events; to send them, use the Track or Pipelines API.

        The API answers 422, raised as :class:`CustomerIOException` with that
        ``status_code``, for more than 100 items, an item without a ``name`` or a
        ``description`` over 255 characters. An ``events`` that isn't a non-empty list
        of dicts raises :class:`CustomerIOException` before anything is sent. Returns
        ``None``: the API answers 204 No Content.
        """
        self._batch_update_data_index("events", events)

    def _batch_update_data_index(self, kind, items):
        if (
            not isinstance(items, list)
            or not items
            or not all(isinstance(item, dict) for item in items)
        ):
            raise CustomerIOException(f"{kind} must be a non-empty list of dicts")
        self.send_request("POST", f"{self.url}/v1/data_index/{kind}", {kind: items})

    def list_workspaces(self):
        """Return the workspaces in your account (``{"workspaces": [...]}``).

        The list holds every workspace in the account, not only the one the API key
        belongs to. Each workspace has its ``id`` and ``name``, and its counts:

        * ``messages_sent``: messages sent via any channel in the current billing
          period.
        * ``billable_messages_sent``: emails sent that count toward billing in the
          current billing period.
        * ``people``: the current count of people profiles in the workspace.
        * ``object_types``: the current count of object types in the workspace.
        * ``objects``: the current count of object profiles in the workspace.

        Customer.io caches these counts, so they can be up to two hours old. The
        call takes no parameters.
        """
        resp = self.send_request("GET", f"{self.url}/v1/workspaces")
        return resp.json()

    def list_audit_logs(
        self,
        *,
        limit=None,
        sort_order=None,
        cursor=None,
        user_id=None,
        service_account_id=None,
        ip_addr=None,
        start_time=None,
        end_time=None,
        object_type=None,
        object_id=None,
        action=None,
        attribute_name=None,
        campaign_id=None,
        campaign_type=None,
    ):
        """Return a page of the audit log of the workspace your key belongs to, newest first.

        The audit log holds the activity in the workspace, like changes to automations,
        segments and imports. To collect logs from several workspaces, use a key from
        each one. The response is ``{"data": [...], "users": [...],
        "pagination": {...}}``, with ``service_accounts`` too when a service account
        is named:

        * ``data``: the entries. Each has its ``id``, a ``timestamp`` (unix seconds),
          the ``user_id`` of the team member who made the change (``0`` when no
          signed-in team member made it), its ``ip_addr``, the
          ``object_type``, ``object_id`` and ``version`` of the object that changed,
          the ``action`` (like ``"Created"``, ``"Updated"`` or ``"Deleted"``), and the
          object as saved after the change in ``data``.
        * ``users`` and ``service_accounts``: the team members (with their email
          addresses) and service accounts named in ``data``.
        * ``pagination``: ``limit``, ``sort_order`` and ``next_cursor``. Pass
          ``next_cursor`` as ``cursor`` to get the next page; it is ``0`` on the last
          page, which can still hold entries.

        Results cover the audit log history your plan includes. On large workspaces,
        filter by ``object_type`` and page with ``cursor`` rather than raising
        ``limit``. The options are keyword-only, left out of the request when ``None``:

        * ``limit``: entries per page, up to 100; the default is 20.
        * ``sort_order``: ``"desc"`` (the default) returns the newest entries first.
          Use ``"asc"`` to poll for new entries: pass the ``id`` of the last entry you
          received as ``cursor`` to get only the entries after it.
        * ``cursor``: an entry ``id``; returns the entries after it with
          ``sort_order="asc"``, or before it with ``"desc"``.
        * ``user_id``, ``service_account_id``: only the actions taken by this team
          member or service account.
        * ``ip_addr``: only entries from IP addresses that start with this value.
        * ``start_time``, ``end_time``: only entries at or after, or at or before, this
          time, in RFC 3339 format, like ``"2026-11-01T00:00:00Z"``.
        * ``object_type``: only one kind of object, as named in each entry's
          ``object_type``, like ``"Segment"``.
        * ``object_id``: only one object. Requires ``object_type``.
        * ``action``: ``"created"``, ``"updated"`` or ``"deleted"``; only one kind of
          change. Requires ``object_type`` or ``object_id``.
        * ``attribute_name``: only entries where this field changed. Requires
          ``object_type`` or ``object_id``.
        * ``campaign_id``: only the actions in one automation. Requires
          ``object_type="CampaignAction"``.
        * ``campaign_type``: ``"triggered_broadcast"`` returns only API-triggered
          broadcasts, ``"exclude_triggered_broadcast"`` leaves them out. Requires
          ``object_type="Campaign"``.

        The API answers 400 for an invalid option, like a ``start_time`` that isn't in
        RFC 3339 format, raised as :class:`CustomerIOException` with that
        ``status_code``.
        """
        params = {
            "limit": limit,
            "sort_order": sort_order,
            "cursor": cursor,
            "user_id": user_id,
            "service_account_id": service_account_id,
            "ip_addr": ip_addr,
            "start_time": start_time,
            "end_time": end_time,
            "object_type": object_type,
            "object_id": object_id,
            "action": action,
            "attribute_name": attribute_name,
        }
        params.update(campaign_id=campaign_id, campaign_type=campaign_type)
        resp = self.send_request("GET", f"{self.url}/v1/audit_logs" + _query_string(params))
        return resp.json()

    def get_audit_log(self, audit_log_id):
        """Return one audit log entry from the workspace your key belongs to.

        The response is ``{"data": {...}}``: the entry, with the fields
        :meth:`list_audit_logs` describes. When a team member or a service account made
        the change, ``user`` (with the team member's email address) or
        ``service_account`` names them. For an update, ``changed_from`` and
        ``changed_to`` hold the values of the fields that changed, before and after.
        ``audit_log_id`` is an entry's ``id``. The API answers 404 when the workspace
        has no entry with this id, raised as :class:`CustomerIOException` with that
        ``status_code``.
        """
        resp = self.send_request("GET", self._audit_log_url("audit_logs", audit_log_id))
        return resp.json()

    def list_account_audit_logs(
        self,
        *,
        limit=None,
        sort_order=None,
        cursor=None,
        user_id=None,
        service_account_id=None,
        ip_addr=None,
        start_time=None,
        end_time=None,
        object_type=None,
        object_id=None,
        action=None,
        attribute_name=None,
    ):
        """Return a page of the account-wide audit log, newest first.

        The account audit log holds sign-ins and failed sign-ins, team members, roles,
        API keys, and single sign-on (SSO) settings. It needs an audit log key, which
        an account admin creates in the UI, and works only while the team member who
        created the key is an account admin. Other App API keys get a 403, raised as
        :class:`CustomerIOException` with that ``status_code``.

        The response and the keyword-only options are those of
        :meth:`list_audit_logs`, without ``campaign_id`` and ``campaign_type``.
        Results cover the audit log history your plan includes.
        """
        params = {
            "limit": limit,
            "sort_order": sort_order,
            "cursor": cursor,
            "user_id": user_id,
            "service_account_id": service_account_id,
            "ip_addr": ip_addr,
            "start_time": start_time,
            "end_time": end_time,
            "object_type": object_type,
            "object_id": object_id,
            "action": action,
            "attribute_name": attribute_name,
        }
        resp = self.send_request("GET", f"{self.url}/v1/account/audit_logs" + _query_string(params))
        return resp.json()

    def get_account_audit_log(self, audit_log_id):
        """Return one account audit log entry.

        The response is shaped like :meth:`get_audit_log`'s; for an update, the entry
        includes the fields that changed. ``audit_log_id`` is an entry's ``id``. Like
        :meth:`list_account_audit_logs`, it needs an audit log key: other App API keys
        get a 403, raised as :class:`CustomerIOException` with that ``status_code``.
        """
        resp = self.send_request("GET", self._audit_log_url("account/audit_logs", audit_log_id))
        return resp.json()

    def _audit_log_url(self, path, audit_log_id):
        return f"{self.url}/v1/{path}/{_path_segment('audit_log_id', audit_log_id)}"

    def start_live_notification(self, request):
        """Start a live notification for a person and return ``{"instance_id": ...}``.

        A live notification is an iOS Live Activity or an Android live notification.
        The response returns the activity's ``instance_id`` (a ULID), the one you sent or
        the one Customer.io generated: pass it to :meth:`update_live_notification`,
        :meth:`end_live_notification` and :meth:`get_live_notification`. On iOS this
        delivers a push-to-start event through APNs, which requires iOS 17.2 or later,
        so the person's device needs a push-to-start token for the
        ``notification_type`` (the iOS SDK registers one); iOS starts also need a
        ``push_payload.alert`` with a title and body. On Android it delivers an FCM data
        message, which the SDK renders without your app being open.

        ``request`` is a dict sent as given, like ``{"identifiers": {"id": "user_123"},
        "notification_type": "io.customer.livenotifications.segments", "attributes":
        {...}, "content_state": {...}}``:

        * ``instance_id``: your own ID for the activity, optional: a ULID you generated
          in the last 24 hours, a new one for each person and each activity. A start
          repeated with the same ``instance_id`` returns it again and doesn't start a
          second activity, even if the first start failed, so you can safely repeat a
          start you got no response to. Leave it out and Customer.io generates one.
        * ``identifiers``: the person, required: a dict with exactly one of ``id``,
          ``email``, ``phone`` or ``cio_id`` (the ID Customer.io sets for the person,
          without the ``cio_`` prefix; the API answers 400 for a prefixed value).
          ``cio_id`` used to be called ``internal``, and that name still works. The
          person must already exist; anonymous profiles can't be targeted.
        * ``notification_type``: the reverse-DNS identifier of the activity type, like
          ``"io.customer.livenotifications.segments"``, required. It must match a type
          your app registered with the SDK.
        * ``attributes``: static fields used to create the activity, like an order
          number; required, at least one. On iOS they can't change after start. The
          shape depends on the ``notification_type``.
        * ``content_state``: the initial dynamic content the device renders; required,
          at least one field. Send the complete state on every call: partial updates
          aren't supported. Date fields are epoch seconds.
        * ``device_id``: the device token of the device to start the activity on.
        * ``platform``: ``"ios"`` or ``"android"``.
        * ``app_identifier``: the app to start the activity on, a bundle ID on iOS or a
          package name on Android. It only matters when your workspace has multiple
          apps; leave it out to target the default app.
        * ``push_payload``: ``{"alert": {"title": ..., "body": ..., "sound": ...}}``,
          the alert shown when the activity starts; required for iOS.
        * ``deep_link``: a link to open when the person taps the activity.
        * ``expiration``: when Customer.io marks the activity ``expired``, a unix
          timestamp in seconds no more than 8 hours in the future; the API answers 400
          for a later one. After that, Customer.io doesn't send any more updates or
          ends for the activity. It doesn't change or remove anything on the person's
          phone: use ``stale_date`` for that. Leave it out, or send ``0`` or a time in
          the past, and the activity expires 8 hours after it starts.
        * ``stale_date``: when the activity's content goes out of date on an iPhone,
          like when a delivery should have arrived, a unix timestamp in seconds in the
          future and no more than 8 hours away. At about that time, iOS tells your
          app's widget, and your widget chooses what to show. Set it at least a few
          minutes ahead, because an iPhone doesn't show an activity that arrives after
          its ``stale_date``. Android ignores it.

        The activity is queued, so :meth:`get_live_notification` can answer 404 for a
        moment after this returns. The API answers 400 for a malformed request, like a
        missing required field, more or fewer than one identifier, an ``instance_id``
        that isn't a recent ULID or a ``stale_date`` that isn't in the future or is
        more than 8 hours away, 404 for a person who doesn't exist, and 409 when you
        already used the ``instance_id`` to start an activity for another person or
        another ``notification_type`` (until that first start is processed, it answers
        200 and sends nothing), raised as :class:`CustomerIOException` with that
        ``status_code``. A ``request`` that isn't a dict, ``identifiers`` that aren't a
        dict, a missing ``notification_type``, or missing or empty ``attributes`` or
        ``content_state`` raises :class:`CustomerIOException` before anything is sent.
        """
        if not isinstance(request, dict):
            raise CustomerIOException("request is required")
        if not isinstance(request.get("identifiers"), dict):
            raise CustomerIOException("identifiers is required")
        notification_type = request.get("notification_type")
        if not isinstance(notification_type, str) or notification_type == "":
            raise CustomerIOException("notification_type is required")
        for field in ("attributes", "content_state"):
            if not request.get(field):
                raise CustomerIOException(f"{field} is required to start a live notification")
        resp = self.send_request("POST", f"{self.url}/v1/live_notifications/start", request)
        return resp.json()

    def update_live_notification(self, request):
        """Push a new content state to a running live notification.

        The device re-renders the activity from the state you send. Returns
        ``{"instance_id": ...}``. ``request`` is a dict sent as given, like
        ``{"instance_id": ..., "content_state": {...}}``:

        * ``instance_id``: the activity's instance ID, returned by
          :meth:`start_live_notification`; required.
        * ``content_state``: the complete new content state; required. Send every
          field, not just the ones that changed: the platforms don't support partial
          updates. Date fields are epoch seconds.
        * ``attributes``: static activity fields, for renderers that need them
          alongside the content state. On iOS, attributes can't change after start.
        * ``push_payload``: ``{"alert": {"title": ..., "body": ..., "sound": ...}}``,
          the alert to accompany the update. It is optional; an alert needs both its
          ``title`` and ``body``.
        * ``deep_link``: a link to open when the person taps the activity.
        * ``stale_date``: when the new content goes out of date on an iPhone, a unix
          timestamp in seconds no more than 8 hours in the future. At about that time,
          iOS tells your app's widget, and your widget chooses what to show. If the
          time has already passed, the content is out of date as soon as it arrives.
          An update without ``stale_date`` clears the earlier one, so send it with
          every update. Android ignores it.

        The API answers 400 when ``instance_id`` isn't a valid ULID, ``stale_date`` is
        negative or more than 8 hours in the future, or an alert is missing its
        ``title`` or ``body``, raised as :class:`CustomerIOException` with
        that ``status_code``. A ``request`` that isn't a dict, or a missing
        ``instance_id``, raises :class:`CustomerIOException` before anything is sent.
        """
        self._check_live_notification_instance(request)
        resp = self.send_request("POST", f"{self.url}/v1/live_notifications/update", request)
        return resp.json()

    def end_live_notification(self, request):
        """End a running live notification, optionally with a final content state.

        On iPhone, the final content can stay on the Lock Screen for up to 4 hours;
        ``dismissal_date`` chooses when iOS removes it. On Android, the SDK normally
        renders the final content as a non-ongoing notification; it cancels the
        notification only when there's no final notification to render.
        Returns ``{"instance_id": ...}``. ``request`` is a dict sent as given, like
        ``{"instance_id": ...}``:

        * ``instance_id``: the activity's instance ID, returned by
          :meth:`start_live_notification`; required.
        * ``content_state``: the final content state to show before the activity ends.
          Defaults to the last state you sent.
        * ``attributes``, ``push_payload`` and ``deep_link``: as for
          :meth:`update_live_notification`.
        * ``dismissal_date``: when iOS removes the ended activity from the Lock
          Screen, a unix timestamp in seconds no more than 4 hours in the future.
          Send ``0`` or a time in the past to remove it right away. Leave it out and
          iOS decides, keeping it for up to 4 hours. Android ignores it.

        The API answers 400 when ``instance_id`` isn't a valid ULID, an alert is
        missing its ``title`` or ``body``, or ``dismissal_date`` is negative or more
        than 4 hours ahead. A ``request`` that isn't a dict, or a missing
        ``instance_id``, raises :class:`CustomerIOException` before anything is sent.
        """
        self._check_live_notification_instance(request)
        resp = self.send_request("POST", f"{self.url}/v1/live_notifications/end", request)
        return resp.json()

    def get_live_notification(self, instance_id):
        """Return a live notification's current state and the status of its last delivery.

        ``instance_id`` is the activity's instance ID, returned by
        :meth:`start_live_notification`. The response has:

        * ``instance_id``, ``notification_type`` and ``platform`` (``"ios"`` or
          ``"android"``).
        * ``state``: ``"active"``, ``"ended"``, ``"expired"`` or ``"failed"``, with
          ``failure_reason`` saying why when it is ``"failed"``.
        * ``started_at``, ``ended_at`` and ``expires_at``: unix timestamps; the last two
          can be ``None``.
        * ``last_delivery``: the most recent delivery, ``{"id": ..., "operation": ...,
          "status": ..., "source": ..., "created_at": ...}``, or ``None``.
          ``operation`` is ``"start"``, ``"update"`` or ``"end"``, and ``status`` is
          ``"queued"``, ``"sent"``, ``"failed"`` or ``"undeliverable"``.

        The API answers 404 when the activity isn't found (a recently started one may
        not be processed yet) and 400 when ``instance_id`` isn't a valid ULID, raised as
        :class:`CustomerIOException` with that ``status_code``.
        """
        resp = self.send_request(
            "GET",
            f"{self.url}/v1/live_notifications/{_path_segment('instance_id', instance_id)}",
        )
        return resp.json()

    def _check_live_notification_instance(self, request):
        if not isinstance(request, dict):
            raise CustomerIOException("request is required")
        instance_id = request.get("instance_id")
        if not isinstance(instance_id, str) or instance_id == "":
            raise CustomerIOException("instance_id is required")

    def _build_session(self):
        session = super()._build_session()
        session.headers["Authorization"] = f"Bearer {self.key}"

        return session


class SendEmailRequest:
    """An object with all the options available for triggering a transactional email message.

    ``auto_create=True`` creates an empty transactional message when ``transactional_message_id``
    is a string that matches none.
    """

    def __init__(
        self,
        transactional_message_id=None,
        to=None,
        identifiers=None,
        _from=None,
        headers=None,
        reply_to=None,
        cc=None,
        bcc=None,
        subject=None,
        preheader=None,
        body=None,
        body_plain=None,
        body_amp=None,
        fake_bcc=None,
        disable_message_retention=None,
        send_to_unsubscribed=None,
        tracked=None,
        queue_draft=None,
        message_data=None,
        attachments=None,
        disable_css_preprocessing=None,
        send_at=None,
        language=None,
        auto_create=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.to = to
        self.identifiers = identifiers
        self._from = _from
        self.headers = headers
        self.reply_to = reply_to
        self.cc = cc
        self.bcc = bcc
        self.subject = subject
        self.preheader = preheader
        self.body = body
        self.body_plain = body_plain
        self.body_amp = body_amp
        self.fake_bcc = fake_bcc
        self.disable_message_retention = disable_message_retention
        self.send_to_unsubscribed = send_to_unsubscribed
        self.tracked = tracked
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.attachments = attachments
        self.disable_css_preprocessing = disable_css_preprocessing
        self.send_at = send_at
        self.language = language
        self.auto_create = auto_create

    def attach(self, name, content, encode=True):
        """Helper method to add base64-encoded attachments."""
        if not self.attachments:
            self.attachments = {}

        if name in self.attachments:
            raise CustomerIOException(f"attachment {name} already exists")

        if encode:
            if isinstance(content, str):
                content = base64.b64encode(content.encode("utf-8")).decode()
            else:
                content = base64.b64encode(content).decode()

        self.attachments[name] = content

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, EMAIL_FIELD_MAP)


class SendPushRequest:
    """An object with all the options available for triggering a transactional push message.

    ``auto_create=True`` creates an empty transactional message when
    ``transactional_message_id`` is a string that matches none.
    """

    def __init__(
        self,
        transactional_message_id=None,
        to=None,
        identifiers=None,
        title=None,
        message=None,
        disable_message_retention=None,
        send_to_unsubscribed=None,
        queue_draft=None,
        message_data=None,
        send_at=None,
        language=None,
        image_url=None,
        link=None,
        custom_data=None,
        custom_payload=None,
        device=None,
        sound=None,
        auto_create=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.to = to
        self.identifiers = identifiers
        self.disable_message_retention = disable_message_retention
        self.send_to_unsubscribed = send_to_unsubscribed
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.send_at = send_at
        self.language = language

        self.title = title
        self.message = message
        self.image_url = image_url
        self.link = link
        self.custom_data = custom_data
        self.custom_payload = custom_payload
        self.device = device
        self.sound = sound
        self.auto_create = auto_create

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, PUSH_FIELD_MAP)


class SendSMSRequest:
    """An object with all the options available for triggering a transactional SMS message.

    ``_from`` (sent as ``from``) overrides the sender with a phone number in E.164 format
    verified in your Twilio account; a sender ID is rejected with a 400. ``tracked`` turns
    link tracking on or off for this send, and ``auto_create=True`` creates an empty
    transactional message when ``transactional_message_id`` is a string that matches none.
    """

    def __init__(
        self,
        transactional_message_id=None,
        to=None,
        identifiers=None,
        disable_message_retention=None,
        send_to_unsubscribed=None,
        queue_draft=None,
        message_data=None,
        send_at=None,
        language=None,
        _from=None,
        tracked=None,
        auto_create=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.to = to
        self.identifiers = identifiers
        self.disable_message_retention = disable_message_retention
        self.send_to_unsubscribed = send_to_unsubscribed
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.send_at = send_at
        self.language = language
        self._from = _from
        self.tracked = tracked
        self.auto_create = auto_create

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, SMS_FIELD_MAP)


class SendWhatsAppRequest:
    """An object with all the options available for triggering a transactional WhatsApp message."""

    def __init__(
        self,
        transactional_message_id=None,
        to=None,
        identifiers=None,
        tracked=None,
        disable_message_retention=None,
        send_to_unsubscribed=None,
        queue_draft=None,
        message_data=None,
        send_at=None,
        language=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.to = to
        self.identifiers = identifiers
        self.tracked = tracked
        self.disable_message_retention = disable_message_retention
        self.send_to_unsubscribed = send_to_unsubscribed
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.send_at = send_at
        self.language = language

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, WHATSAPP_FIELD_MAP)


class SendInboxMessageRequest:
    """An object with all the options available for triggering a transactional inbox message.

    ``to`` optionally overrides the recipient, which is normally the person in
    ``identifiers``. ``auto_create=True`` creates an empty transactional message when
    ``transactional_message_id`` is a new string; it has no content until you add it in the UI.
    """

    def __init__(
        self,
        transactional_message_id=None,
        identifiers=None,
        disable_message_retention=None,
        queue_draft=None,
        message_data=None,
        send_at=None,
        language=None,
        to=None,
        auto_create=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.identifiers = identifiers
        self.disable_message_retention = disable_message_retention
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.send_at = send_at
        self.language = language
        self.to = to
        self.auto_create = auto_create

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, INBOX_FIELD_MAP)


class SendInAppRequest:
    """An object with all the options available for triggering a transactional in-app message.

    ``auto_create=True`` creates an empty transactional message when
    ``transactional_message_id`` is a new string; it has no content until you add it in the UI.
    """

    def __init__(
        self,
        transactional_message_id=None,
        identifiers=None,
        disable_message_retention=None,
        queue_draft=None,
        message_data=None,
        send_at=None,
        language=None,
        auto_create=None,
    ):
        self.transactional_message_id = transactional_message_id
        self.identifiers = identifiers
        self.disable_message_retention = disable_message_retention
        self.queue_draft = queue_draft
        self.message_data = message_data
        self.send_at = send_at
        self.language = language
        self.auto_create = auto_create

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, IN_APP_FIELD_MAP)


class TriggerBroadcastRequest:
    """The options for triggering an API-triggered broadcast with
    :meth:`APIClient.trigger_broadcast`. Every option is keyword-only and optional, and
    only the ones you set are sent.

    The audience, at most one of these; with none, the broadcast sends to the
    recipients saved on it:

    * ``recipients``: a filter of segment and attribute conditions, combined with
      ``and``, ``or`` and ``not``, evaluated when the send fires.
    * ``ids``, ``emails``: lists of people's ids or email addresses.
    * ``phones``: a list of phone numbers, matched to the ``phone`` attribute of people
      in the workspace; include the country code.
    * ``per_user_data``: a list of dicts, each with an ``id``, ``email`` or ``phone``
      and that person's ``data``.
    * ``data_file_url``: the URL of a file with one ``per_user_data`` entry per line.

    The people must already exist: a trigger doesn't create anyone. ``ids``,
    ``emails``, ``phones`` and ``per_user_data`` take up to 10,000 people each.

    The other options:

    * ``data``: a dict for the broadcast's Liquid, as ``{{trigger.<key>}}``.
    * ``id_ignore_missing``, ``email_ignore_missing``, ``phone_ignore_missing``:
      ``True`` skips ids, addresses or numbers that match no one instead of failing
      the trigger.
    * ``email_add_duplicates``, ``phone_add_duplicates``: ``True`` sends to every
      person who holds an address or number instead of failing the trigger. The phone
      flags apply to ``phones`` and to the ``phone`` key in ``per_user_data`` and
      ``data_file_url`` entries.
    * ``scheduled_at``: a Unix timestamp in seconds to send at; ``0`` or unset sends
      now. A scheduled trigger can be cancelled with
      :meth:`APIClient.cancel_broadcast_trigger` until it fires.
    * ``expires_after``: seconds after the send starts past which unsent messages are
      discarded, up to 2592000 (30 days); a send with ``rate_limit`` expires after 30
      days when it's unset.
    * ``rate_limit``: a dict like ``{"rate": 1000, "period": "hour"}`` (``period`` is
      ``"minute"``, ``"hour"`` or ``"day"``; optional ``spread``, ``True`` by default)
      that lets people enter the broadcast at that rate instead of all at once.
    * ``filter``: segment, attribute and device attribute conditions that narrow the
      audience to the people who also match them. It needs ``recipients`` or a
      non-empty list or data file to narrow; the recipients saved on the broadcast
      can't be narrowed.
    """

    def __init__(
        self,
        *,
        recipients=None,
        ids=None,
        emails=None,
        phones=None,
        per_user_data=None,
        data_file_url=None,
        data=None,
        id_ignore_missing=None,
        email_ignore_missing=None,
        email_add_duplicates=None,
        phone_ignore_missing=None,
        phone_add_duplicates=None,
        scheduled_at=None,
        expires_after=None,
        rate_limit=None,
        filter=None,
    ):
        self.recipients = recipients
        self.ids = ids
        self.emails = emails
        self.phones = phones
        self.per_user_data = per_user_data
        self.data_file_url = data_file_url
        self.data = data
        self.id_ignore_missing = id_ignore_missing
        self.email_ignore_missing = email_ignore_missing
        self.email_add_duplicates = email_add_duplicates
        self.phone_ignore_missing = phone_ignore_missing
        self.phone_add_duplicates = phone_add_duplicates
        self.scheduled_at = scheduled_at
        self.expires_after = expires_after
        self.rate_limit = rate_limit
        self.filter = filter

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, TRIGGER_BROADCAST_FIELD_MAP)


class TriggerNewsletterRequest:
    """The options for triggering a repeatable send (a newsletter in the API) with
    :meth:`APIClient.trigger_newsletter`. Every option is keyword-only and optional,
    and only the ones you set are sent.

    The audience, at most one of these; with none, Customer.io sends to the people
    who match the conditions you set on the repeatable send, and the API answers 422
    when it has none:

    * ``recipients``: the conditions that define the people who get the repeatable
      send, evaluated when the trigger sends.
    * ``ids``, ``emails``: lists of people's ids or email addresses.
    * ``phones``: a list of phone numbers, matched to the ``phone`` attribute of people
      in your workspace; include the country code.
    * ``per_user_data``: a list of dicts, each with an ``id``, ``email`` or ``phone``
      and that person's ``data``.
    * ``data_file_url``: the URL of a JSON Lines file with one such entry per line.

    Each person must already exist: the trigger cannot create people. ``ids``,
    ``emails``, ``phones`` and ``per_user_data`` take up to 10,000 people each, and the
    API answers 422 when one of them is an empty list.

    The other options:

    * ``data``: a dict for the message's Liquid, as ``{{trigger.<key>}}``, up to 50KB
      by default.
    * ``id_ignore_missing``, ``email_ignore_missing``, ``phone_ignore_missing``:
      ``True`` skips ids, addresses or numbers that match no person and sends to the
      rest, instead of failing the trigger.
    * ``email_add_duplicates``, ``phone_add_duplicates``: ``True`` sends to every
      person with an address or number that belongs to more than one person, instead
      of failing the trigger. The phone flags apply to ``phones`` and to the
      ``phone`` key in ``per_user_data`` and ``data_file_url`` entries.
    * ``scheduled_at``: the Unix timestamp in seconds when the trigger sends; ``0`` or
      unset sends now. A timestamp more than 5 minutes in the past is refused. Cancel
      a trigger with :meth:`APIClient.cancel_newsletter_trigger`.
    * ``expires_after``: seconds after the send starts that the trigger expires, up
      to 2592000 (30 days); unsent messages are discarded. ``0`` or unset uses the
      expiry of the repeatable send.
    * ``rate_limit``: a dict like ``{"rate": 1000, "period": "hour"}`` (``period`` is
      ``"minute"``, ``"hour"`` or ``"day"``; optional ``spread``, ``True`` by default)
      that sends at that rate instead of all at once. Unset uses the rate limit of
      the repeatable send.
    * ``filter``: conditions, including device attributes, that limit the audience to
      the people who also match them, checked when the trigger sends. Send it with
      ``recipients``, a list that is not empty, or ``data_file_url``; otherwise the
      API answers 422.
    """

    def __init__(
        self,
        *,
        recipients=None,
        ids=None,
        emails=None,
        phones=None,
        per_user_data=None,
        data_file_url=None,
        data=None,
        id_ignore_missing=None,
        email_ignore_missing=None,
        email_add_duplicates=None,
        phone_ignore_missing=None,
        phone_add_duplicates=None,
        scheduled_at=None,
        expires_after=None,
        rate_limit=None,
        filter=None,
    ):
        self.recipients = recipients
        self.ids = ids
        self.emails = emails
        self.phones = phones
        self.per_user_data = per_user_data
        self.data_file_url = data_file_url
        self.data = data
        self.id_ignore_missing = id_ignore_missing
        self.email_ignore_missing = email_ignore_missing
        self.email_add_duplicates = email_add_duplicates
        self.phone_ignore_missing = phone_ignore_missing
        self.phone_add_duplicates = phone_add_duplicates
        self.scheduled_at = scheduled_at
        self.expires_after = expires_after
        self.rate_limit = rate_limit
        self.filter = filter

    def _to_dict(self):
        """Build a request payload from the object."""
        return _payload_from_fields(self, TRIGGER_NEWSLETTER_FIELD_MAP)
