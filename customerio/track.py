"""
Implements the client that interacts with Customer.io's Track API using Site ID and API Keys.
"""

import warnings
from datetime import datetime
from urllib.parse import quote

from customerio.constants import CIOID, EMAIL, ID

from .api import _path_segment, _query_string
from .client_base import ClientBase, CustomerIOException
from .regions import Region, Regions


class CustomerIO(ClientBase):
    def __init__(
        self,
        site_id=None,
        api_key=None,
        host=None,
        region=Regions.US,
        port=None,
        url_prefix=None,
        json_encoder=None,
        retries=3,
        timeout=10,
        backoff_factor=0.02,
        use_connection_pooling=True,
    ):
        if not isinstance(region, Region):
            raise CustomerIOException("invalid region provided")

        self.host = host or region.track_host
        self.port = port or 443
        self.url_prefix = url_prefix or "/api/v1"
        self.api_key = api_key
        self.site_id = site_id

        if json_encoder is not None:
            warnings.warn(
                "With the switch to using requests library the `json_encoder` param is no longer used.",
                DeprecationWarning,
                stacklevel=2,
            )

        self.setup_base_url()
        super().__init__(
            retries=retries,
            timeout=timeout,
            backoff_factor=backoff_factor,
            use_connection_pooling=use_connection_pooling,
        )

    def _url_encode(self, id):
        return quote(str(id), safe="")

    def setup_base_url(self):
        template = "https://{host}:{port}/{prefix}"
        if self.port == 443:
            template = "https://{host}/{prefix}"

        if "://" in self.host:
            self.host = self.host.split("://")[1]

        self.base_url = template.format(
            host=self.host.strip("/"),
            port=self.port,
            prefix=self.url_prefix.strip("/"),
        )

    def get_customer_query_string(self, customer_id):
        """Generates a customer API path."""
        return f"{self.base_url}/customers/{self._url_encode(customer_id)}"

    def get_event_query_string(self, customer_id):
        """Generates an event API path."""
        return f"{self.base_url}/customers/{self._url_encode(customer_id)}/events"

    def get_events_query_string(self):
        """Returns the events API path."""
        return f"{self.base_url}/events"

    def get_device_query_string(self, customer_id):
        """Generates a device API path."""
        return f"{self.base_url}/customers/{self._url_encode(customer_id)}/devices"

    def identify(self, id, **kwargs):
        """Identify a single customer by their unique id, and optionally add attributes."""
        if id is None or id == "":
            raise CustomerIOException("id cannot be blank in identify")
        url = self.get_customer_query_string(id)
        return self.send_request("PUT", url, kwargs)

    def track(self, customer_id, name, data=None, id=None, timestamp=None, *, event_type=None):
        """Track an event for a given customer_id.

        ``event_type`` (keyword-only, optional) sets the event's top-level ``type``:
        ``"page"`` for a website page view, ``"screen"`` for a mobile app screen view
        (``name`` is then the page or screen the person viewed), or ``"event"``. It is
        sent as given when set and left out when ``None``, so the event gets the
        ``event`` type.
        """
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in track")
        url = self.get_event_query_string(customer_id)
        post_data = self._build_event(name, data, id=id, timestamp=timestamp, event_type=event_type)
        return self.send_request("POST", url, post_data)

    def track_anonymous(
        self, anonymous_id, name, data=None, id=None, timestamp=None, *, event_type=None
    ):
        """Track an event for a given anonymous_id.

        ``event_type`` (keyword-only, optional) sets the event's top-level ``type``,
        as in :meth:`track`: ``"page"``, ``"screen"`` or ``"event"``. It is sent as
        given when set and left out when ``None``.
        """
        url = self.get_events_query_string()
        post_data = self._build_event(name, data, id=id, timestamp=timestamp, event_type=event_type)
        if anonymous_id is not None and anonymous_id != "":
            post_data["anonymous_id"] = anonymous_id

        return self.send_request("POST", url, post_data)

    def pageview(self, customer_id, page, **data):
        """Track a pageview for a given customer_id."""
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in pageview")
        url = self.get_event_query_string(customer_id)
        post_data = {
            "type": "page",
            "name": page,
            "data": self._sanitize(data),
        }
        return self.send_request("POST", url, post_data)

    def backfill(self, customer_id, name, timestamp, **data):
        """Backfill an event (track with timestamp) for a given customer_id."""
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in backfill")

        url = self.get_event_query_string(customer_id)

        if isinstance(timestamp, datetime):
            timestamp = self._datetime_to_timestamp(timestamp)
        elif not isinstance(timestamp, int):
            try:
                timestamp = int(timestamp)
            except Exception as e:
                raise CustomerIOException(f"{timestamp} is not a valid timestamp ({e})") from e

        post_data = {
            "name": name,
            "data": self._sanitize(data),
            "timestamp": timestamp,
        }

        return self.send_request("POST", url, post_data)

    def _build_event(self, name, data=None, id=None, timestamp=None, event_type=None):
        post_data = {
            "name": name,
            "data": self._sanitize(data or {}),
        }
        if event_type is not None:
            post_data["type"] = event_type
        if id is not None:
            post_data["id"] = id
        if timestamp is not None:
            if isinstance(timestamp, datetime):
                timestamp = self._datetime_to_timestamp(timestamp)
            elif isinstance(timestamp, int):
                pass
            else:
                try:
                    timestamp = int(timestamp)
                except (ValueError, TypeError, OverflowError):
                    timestamp = None
            if timestamp is not None:
                post_data["timestamp"] = timestamp
        return post_data

    def delete(self, customer_id):
        """Delete a customer profile."""
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in delete")

        url = self.get_customer_query_string(customer_id)
        return self.send_request("DELETE", url, {})

    def add_device(self, customer_id, device_id, platform, **data):
        """Add a device to a customer profile."""
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in add_device")

        if device_id is None or device_id == "":
            raise CustomerIOException("device_id cannot be blank in add_device")

        if platform is None or platform == "":
            raise CustomerIOException("platform cannot be blank in add_device")

        data.update(
            {
                "id": device_id,
                "platform": platform,
            }
        )
        payload = {"device": data}
        url = self.get_device_query_string(customer_id)
        return self.send_request("PUT", url, payload)

    def delete_device(self, customer_id, device_id):
        """Delete a device from a customer profile."""
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in delete_device")

        if device_id is None or device_id == "":
            raise CustomerIOException("device_id cannot be blank in delete_device")

        url = self.get_device_query_string(customer_id)
        delete_url = f"{url}/{self._url_encode(device_id)}"
        return self.send_request("DELETE", delete_url, {})

    def suppress(self, customer_id):
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in suppress")

        return self.send_request(
            "POST",
            f"{self.base_url}/customers/{self._url_encode(customer_id)}/suppress",
            {},
        )

    def unsuppress(self, customer_id):
        if customer_id is None or customer_id == "":
            raise CustomerIOException("customer_id cannot be blank in unsuppress")

        return self.send_request(
            "POST",
            f"{self.base_url}/customers/{self._url_encode(customer_id)}/unsuppress",
            {},
        )

    def is_valid_id_type(self, id_type):
        return id_type in {ID, EMAIL, CIOID}

    def merge_customers(self, primary_id_type, primary_id, secondary_id_type, secondary_id):
        """Merge secondary profile into primary profile."""
        if not self.is_valid_id_type(primary_id_type):
            raise CustomerIOException("invalid primary id type")

        if not self.is_valid_id_type(secondary_id_type):
            raise CustomerIOException("invalid secondary id type")

        if primary_id is None or primary_id == "":
            raise CustomerIOException("primary customer_id cannot be blank")

        if secondary_id is None or secondary_id == "":
            raise CustomerIOException("secondary customer_id cannot be blank")

        url = f"{self.base_url}/merge_customers"
        post_data = {
            "primary": {primary_id_type: primary_id},
            "secondary": {secondary_id_type: secondary_id},
        }
        return self.send_request("POST", url, post_data)

    def add_customers_to_segment(self, segment_id, ids, id_type=None):
        """Add people to a manual segment.

        ``segment_id`` is the segment's numeric id (see
        :meth:`APIClient.create_segment`). ``ids`` is a non-empty list of up to 1000
        identifiers, all of the kind ``id_type`` names: ``"id"``, ``"email"``,
        ``"cio_id"`` or ``"phone"`` (phone numbers in E.164 format). ``id_type`` is
        optional; without it the API reads the values as ``id``. ``email`` and ``phone``
        work only when they are identifiers in your workspace. The API doesn't check
        that the people exist and doesn't create profiles. Data-driven segments can't
        be changed this way.
        """
        return self._change_segment(segment_id, ids, id_type, "add_customers")

    def remove_customers_from_segment(self, segment_id, ids, id_type=None):
        """Remove people from a manual segment.

        The arguments work as in :meth:`add_customers_to_segment`.
        """
        return self._change_segment(segment_id, ids, id_type, "remove_customers")

    def _change_segment(self, segment_id, ids, id_type, action):
        segment = _path_segment("segment_id", segment_id)
        if not isinstance(ids, list) or not ids:
            raise CustomerIOException("ids must be a non-empty list")
        query = _query_string({"id_type": id_type})
        url = f"{self.base_url}/segments/{segment}/{action}{query}"
        return self.send_request("POST", url, {"ids": self._stringify_list(ids)})

    def batch(self, operations):
        """Send multiple operations in a single request.

        Each operation is a dict with at minimum 'type' and 'action' keys.
        See https://customer.io/docs/api/track/#operation/batch
        """
        if not operations:
            raise CustomerIOException("operations cannot be empty in batch")

        if self.port == 443:
            url = f"https://{self.host}/api/v2/batch"
        else:
            url = f"https://{self.host}:{self.port}/api/v2/batch"
        return self.send_request("POST", url, {"batch": operations})

    def entity(self, operation):
        """Send one operation to the v2 entity endpoint (``POST /api/v2/entity``).

        ``operation`` is a dict in the same form as one item of :meth:`batch`: its
        ``type`` (``"person"``, ``"object"`` or ``"delivery"``) and ``action`` (such
        as ``"identify"``, ``"event"`` or ``"delete"``) choose what it does, and the
        other keys depend on that pair, for example ``identifiers`` and
        ``attributes`` on a person identify. It's sent as given, with ``datetime``
        values turned into Unix timestamps as in :meth:`batch`, and must be smaller
        than 32 KB. See https://customer.io/docs/api/track/#operation/entity

        Raises :class:`CustomerIOException` before sending when ``operation`` is not
        a non-empty dict. Returns the response, as :meth:`batch` does.
        """
        if not isinstance(operation, dict) or not operation:
            raise CustomerIOException("operation must be a non-empty dict")
        return self.send_request("POST", self._track_v2_url("entity"), operation)

    def _track_v2_url(self, path):
        if self.port == 443:
            return f"https://{self.host}/api/v2/{path}"
        return f"https://{self.host}:{self.port}/api/v2/{path}"

    def get_account_region(self):
        """Return the region and Track API URL for these credentials.

        The response is ``{"url": ..., "region": ..., "environment_id": ...}``:
        ``url`` is the Track API URL to use (``"https://track.customer.io"`` or
        ``"https://track-eu.customer.io"``), ``region`` is ``"us"`` or ``"eu"``, and
        ``environment_id`` is the id of the workspace the credentials are for. Either
        region's Track API answers with the same region.
        """
        resp = self.send_request("GET", f"{self.base_url}/accounts/region")
        return resp.json()

    def submit_form(self, form_id, data):
        """Submit a form response for a person (``POST /api/v1/forms/{form_id}/submit``).

        ``form_id`` is a form identifier of your choosing; if Customer.io doesn't
        recognize it, it creates a new form connection, found on the Connections tab
        of the Integrations page. ``data`` is a non-empty dict of form fields, sent as
        ``{"data": {...}}``. Values must be strings. It must hold one identifier,
        ``id`` or ``email`` (as your workspace allows), or a field mapped to one; a
        person who doesn't exist yet is created. Customer.io ignores the reserved
        keys ``form_id``, ``form_name``, ``form_type``, ``form_url`` and
        ``form_url_param``.

        Raises :class:`CustomerIOException` before sending when ``form_id`` is missing
        or ``data`` is not a non-empty dict. Returns the response; the API answers 204
        No Content.
        """
        form = _path_segment("form_id", form_id)
        if not isinstance(data, dict) or not data:
            raise CustomerIOException("data must be a non-empty dict")
        return self.send_request("POST", f"{self.base_url}/forms/{form}/submit", {"data": data})

    def report_metric(self, data):
        """Report a delivery metric to Customer.io (``POST /api/v1/metrics``).

        Use it for messages you deliver or track outside Customer.io's own channels
        and SDKs. ``data`` is a dict sent as given, with ``datetime`` values turned
        into Unix timestamps:

        - ``delivery_id``: the ``CIO-Delivery-ID`` of the message (required).
        - ``metric``: what happened, such as ``"delivered"``, ``"opened"``,
          ``"clicked"``, ``"converted"`` or ``"bounced"``. The API requires it, and
          the values it accepts depend on the delivery's channel.
        - ``timestamp``: when it happened, in Unix seconds (optional).
        - ``recipient``: who received the message, as a string: an email address,
          phone number or device id (optional).
        - ``reason``: why a failure metric like ``"bounced"`` happened (optional).
        - ``href``: the link a ``"clicked"`` metric is for (optional).

        The endpoint needs no authentication; the delivery id says which message
        the metric is for. Raises :class:`CustomerIOException` before sending when
        ``data`` is not a dict or has no ``delivery_id`` or ``metric``, and when the
        API refuses the metric (400). Returns the response.
        See https://customer.io/docs/api/track/#operation/metrics
        """
        if not isinstance(data, dict):
            raise CustomerIOException("data must be a dict")
        if data.get("delivery_id") is None or data.get("delivery_id") == "":
            raise CustomerIOException("delivery_id is required")
        # The API also takes the metric as "event" when "metric" is absent, so such
        # a dict is sent as before.
        event = data.get("event") if "metric" not in data else None
        if data.get("metric") is None and not (isinstance(event, str) and event != ""):
            raise CustomerIOException("metric is required.")
        return self.send_request("POST", f"{self.base_url}/metrics", data)

    def unsubscribe(self, delivery_id, unsubscribe=True):
        """Unsubscribe the person a message went to (``POST /unsubscribe/{delivery_id}``).

        For a custom unsubscribe page: ``delivery_id`` is the ``CIO-Delivery-ID`` of
        the message the person unsubscribed from. With ``unsubscribe=True`` (the
        default) Customer.io sets the person's ``unsubscribed`` attribute to true and
        attributes the unsubscribe to that delivery; ``unsubscribe=False`` sets it back
        to false. Custom subscription attributes are not changed: update them with
        :meth:`identify`.

        The request goes to the root of the Track API host, not under ``/api/v1``,
        and needs no authentication. Raises :class:`CustomerIOException` before
        sending when ``delivery_id`` is missing, and when the API refuses the request
        (400). Returns the response.
        See https://customer.io/docs/api/track/#operation/unsubscribe
        """
        delivery = _path_segment("delivery_id", delivery_id)
        return self.send_request(
            "POST", self._track_root_url(f"unsubscribe/{delivery}"), {"unsubscribe": unsubscribe}
        )

    def _track_root_url(self, path):
        host = self.host.strip("/")
        if self.port == 443:
            return f"https://{host}/{path}"
        return f"https://{host}:{self.port}/{path}"

    def _build_session(self):
        session = super()._build_session()
        session.auth = (self.site_id, self.api_key)

        return session
