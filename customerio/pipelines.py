"""
Implements the client for the Pipelines (Data Pipelines) API: identify, track, page,
screen, group, alias and batch calls.
"""

import math
import uuid
from datetime import datetime, timezone

from .client import KEY_PREFIX, _BearerAuth, _require_https
from .client_base import ClientBase, ClientVersion, CustomerIOException
from .regions import Region, Regions

# The Pipelines API runs on its own hosts, one per region.
PIPELINES_URLS = {
    Regions.US: "https://cdp.customer.io/v1",
    Regions.EU: "https://cdp-eu.customer.io/v1",
}

# The call types a batch item can name in its ``type``.
_BATCH_TYPES = ("identify", "track", "page", "screen", "group", "alias")


def _is_empty(value):
    """``True`` for ``None``, an empty or whitespace string, or a non-finite float."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, float):
        return not math.isfinite(value)
    return False


class PipelinesClient(ClientBase):
    """Client for the Customer.io Pipelines (Data Pipelines) API.

    Sends identify, track, page, screen, group and alias calls, one at a time or in a
    batch. It authenticates with a secret (``sk_…``) API key, sent as a Bearer token, or
    with a legacy Data Pipelines source write key, sent with HTTP Basic auth (the key as
    the username, a blank password).

    Each method takes a dict sent as given, with the Pipelines field names, which are
    camelCase (``userId``, ``anonymousId``, ``groupId``, ``previousId``, ``messageId``).
    Before sending, a call fills in ``messageId`` (a UUID), ``timestamp`` (the current
    time as an ISO-8601 string) and ``context.library`` (this package's name and
    version) when the payload doesn't set them. A ``datetime`` ``timestamp`` is sent as
    an ISO-8601 string; other ``datetime`` values are sent as Unix timestamps, as in the
    rest of this package.

    Each method returns the API's JSON response as a dict, and raises
    :class:`CustomerIOException` when the API answers with a status outside 2xx, or
    before sending when a required field is missing.
    """

    def __init__(
        self,
        write_key,
        region=None,
        url=None,
        strict_mode=False,
        default_context=None,
        retries=3,
        timeout=10,
        backoff_factor=0.02,
        use_connection_pooling=True,
    ):
        """Create a Pipelines client.

        * ``write_key``: your secret (``sk_…``) API key, or your legacy Data Pipelines
          source write key. Surrounding whitespace is removed.
        * ``region``: ``Regions.US`` or ``Regions.EU``. With an ``sk_us_…`` or
          ``sk_eu_…`` key the region comes from the key, and passing the other region
          raises. A write key defaults to ``Regions.US``. A custom ``Region`` needs
          ``url``.
        * ``url``: the base URL to send to instead of the region's, including the
          ``/v1`` path, like ``"https://cdp.example.com/v1"``. With an API key it must
          start with ``https://``, since the key goes with every request.
        * ``strict_mode``: when ``True``, sends ``X-Strict-Mode: 1`` with every request,
          so the API checks each payload and answers with an error status instead of
          accepting and dropping a malformed one.
        * ``default_context``: a dict of ``context`` values sent with every call, like
          ``{"ip": "...", "locale": "en-US"}``. A call's own ``context`` wins on a
          conflict.
        * ``retries``, ``timeout``, ``backoff_factor`` and ``use_connection_pooling``
          work as on the other clients.

        Raises :class:`CustomerIOException` when ``write_key`` is empty, ``region`` is
        not a ``Region`` or doesn't match the key, or ``url`` isn't allowed.
        """
        # A key read from a file often ends in a newline.
        write_key = write_key.strip() if isinstance(write_key, str) else write_key
        if not write_key:
            raise CustomerIOException("write_key is required")
        if region is not None and not isinstance(region, Region):
            raise CustomerIOException("invalid region provided")
        if default_context is not None and not isinstance(default_context, dict):
            raise CustomerIOException("default_context must be a dict")

        match = KEY_PREFIX.match(write_key)
        self._bearer = match is not None
        if match:
            key_region = Regions.EU if match.group(2) == "eu" else Regions.US
            # The other region's host would accept the call and drop it.
            if region in (Regions.US, Regions.EU) and region != key_region:
                raise CustomerIOException(
                    f"region {region.name} does not match the {key_region.name} region of this key"
                )
            region = region or key_region
            if url:
                _require_https("url", url)
        self.region = region or Regions.US

        if url:
            self.url = url.rstrip("/")
        elif self.region in PIPELINES_URLS:
            self.url = PIPELINES_URLS[self.region]
        else:
            raise CustomerIOException("url is required with a custom region")

        self.write_key = write_key
        self.strict_mode = bool(strict_mode)
        self.default_context = dict(default_context or {})
        self._library = {"name": "customerio-python", "version": ClientVersion}
        super().__init__(
            retries=retries,
            timeout=timeout,
            backoff_factor=backoff_factor,
            use_connection_pooling=use_connection_pooling,
        )

    def identify(self, payload):
        """Create or update a person and their traits.

        ``payload`` needs a ``userId`` or an ``anonymousId``; ``traits`` holds the
        person's attributes, like ``{"userId": "123", "traits": {"plan": "pro"}}``.
        """
        self._check_call("identify", payload)
        return self._post("/identify", payload)

    def track(self, payload):
        """Record an event for a person, or for a group.

        ``payload`` needs a ``userId``, an ``anonymousId`` or a ``groupId``, and an
        ``event`` name; ``properties`` holds the event's attributes.
        """
        self._check_call("track", payload)
        return self._post("/track", payload)

    def page(self, payload):
        """Record a page view.

        ``payload`` needs a ``userId`` or an ``anonymousId``, and takes an optional
        ``name``, ``category`` and ``properties``.
        """
        self._check_call("page", payload)
        return self._post("/page", payload)

    def screen(self, payload):
        """Record a mobile screen view.

        ``payload`` needs a ``userId`` or an ``anonymousId``, and takes an optional
        ``name``, ``category`` and ``properties``.
        """
        self._check_call("screen", payload)
        return self._post("/screen", payload)

    def group(self, payload):
        """Create or update a group, like a company or account, and optionally add a person.

        ``payload`` needs a ``groupId``; ``traits`` holds the group's attributes. With a
        ``userId`` or an ``anonymousId``, that person is added to the group.
        """
        self._check_call("group", payload)
        return self._post("/group", payload)

    def alias(self, payload):
        """Merge a previous identity into a person.

        ``payload`` needs a ``userId`` or an ``anonymousId``, and the ``previousId``
        to merge into it.
        """
        self._check_call("alias", payload)
        return self._post("/alias", payload)

    def batch(self, items):
        """Send several calls in one request.

        ``items`` is a non-empty list of payload dicts, each with a ``type`` naming the
        call (``"identify"``, ``"track"``, ``"page"``, ``"screen"``, ``"group"`` or
        ``"alias"``). Each item gets its own ``messageId``, ``timestamp`` and
        ``context.library`` when it doesn't set them. A batch can be up to 500 KB.

        Before anything is sent, each item is checked like its single call, and an item
        with no ``type``, another ``type`` or a missing field raises
        :class:`CustomerIOException` naming its index, like
        ``"items[2]: groupId is required"``.
        """
        if not isinstance(items, (list, tuple)) or len(items) == 0:
            raise CustomerIOException("items is required")
        if not all(isinstance(item, dict) for item in items):
            raise CustomerIOException("each item must be a dict")
        for index, item in enumerate(items):
            self._check_batch_item(index, item)
        body = {"batch": [self._envelope(item) for item in items]}
        resp = self.send_request("POST", self.url + "/batch", body)
        return self._json(resp)

    def _require_payload(self, payload):
        if not isinstance(payload, dict):
            raise CustomerIOException("payload must be a dict")

    def _check_call(self, call_type, payload):
        """Raise when ``payload`` lacks a field its call needs.

        These are the fields the API refuses a call without in strict mode, and drops
        it without otherwise.
        """
        self._require_payload(payload)
        if call_type == "track":
            self._require_identity(payload, "groupId")
            self._require(payload, "event")
        elif call_type == "group":
            self._require(payload, "groupId")
        elif call_type == "alias":
            self._require_identity(payload)
            self._require(payload, "previousId")
        else:
            self._require_identity(payload)

    def _check_batch_item(self, index, item):
        """Check a batch item like its single call, naming its index on failure."""
        try:
            call_type = item.get("type")
            if _is_empty(call_type):
                raise CustomerIOException("type is required")
            if call_type not in _BATCH_TYPES:
                raise CustomerIOException(
                    f"type must be one of {', '.join(_BATCH_TYPES[:-1])} or {_BATCH_TYPES[-1]}"
                )
            self._check_call(call_type, item)
        except CustomerIOException as e:
            raise CustomerIOException(f"items[{index}]: {e}") from None

    def _require_identity(self, payload, *also):
        """Need one of ``userId``, ``anonymousId`` and the ``also`` fields."""
        fields = ("userId", "anonymousId", *also)
        if all(_is_empty(payload.get(field)) for field in fields):
            raise CustomerIOException(f"{', '.join(fields[:-1])} or {fields[-1]} is required")

    def _require(self, payload, field):
        if _is_empty(payload.get(field)):
            raise CustomerIOException(f"{field} is required")

    def _post(self, path, payload):
        # The envelope is built once, so a retried request sends the same messageId.
        resp = self.send_request("POST", self.url + path, self._envelope(payload))
        return self._json(resp)

    def _json(self, resp):
        return resp.json() if resp.content else None

    def _envelope(self, payload):
        """Fill in ``messageId``, ``timestamp`` and ``context.library`` when unset."""
        call_context = payload.get("context") or {}
        if not isinstance(call_context, dict):
            raise CustomerIOException("context must be a dict")
        context = {**self.default_context, "library": self._library, **call_context}
        if call_context.get("library") is None:
            context["library"] = self._library

        timestamp = payload.get("timestamp")
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)
        if isinstance(timestamp, datetime):
            timestamp = self._iso_timestamp(timestamp)

        message_id = payload.get("messageId")
        return {
            **payload,
            "messageId": str(uuid.uuid4()) if message_id is None else message_id,
            "timestamp": timestamp,
            "context": context,
        }

    def _iso_timestamp(self, dt):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _build_session(self):
        session = super()._build_session()
        if self._bearer:
            # Set as session.auth so a matching .netrc entry can't replace it.
            session.auth = _BearerAuth(self.write_key)
        else:
            session.auth = (self.write_key, "")
        if self.strict_mode:
            session.headers["X-Strict-Mode"] = "1"
        return session
