"""
Implements the base client that is used by other classes to make requests.
"""

import math
import socket
from datetime import datetime, timezone
from importlib.metadata import version

from requests import Session
from requests.adapters import DEFAULT_POOLBLOCK, HTTPAdapter
from urllib3.connection import HTTPConnection
from urllib3.util.retry import Retry

ClientVersion = version("customerio")

TCP_KEEPALIVE_IDLE_TIMEOUT = 300
TCP_KEEPALIVE_INTERVAL = 60


def _tcp_keepalive_socket_options():
    tcp_protocol = getattr(socket, "SOL_TCP", socket.IPPROTO_TCP)
    tcp_keepidle = getattr(socket, "TCP_KEEPIDLE", getattr(socket, "TCP_KEEPALIVE", None))

    options = list(HTTPConnection.default_socket_options)
    keepalive_options = [(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)]
    if tcp_keepidle is not None:
        keepalive_options.append((tcp_protocol, tcp_keepidle, TCP_KEEPALIVE_IDLE_TIMEOUT))
    if hasattr(socket, "TCP_KEEPINTVL"):
        keepalive_options.append((tcp_protocol, socket.TCP_KEEPINTVL, TCP_KEEPALIVE_INTERVAL))

    for option in keepalive_options:
        if option not in options:
            options.append(option)

    return options


class TCPKeepAliveHTTPAdapter(HTTPAdapter):
    def init_poolmanager(self, connections, maxsize, block=DEFAULT_POOLBLOCK, **pool_kwargs):
        pool_kwargs.setdefault("socket_options", _tcp_keepalive_socket_options())
        super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)

    def proxy_manager_for(self, proxy, **proxy_kwargs):
        proxy_kwargs.setdefault("socket_options", _tcp_keepalive_socket_options())
        return super().proxy_manager_for(proxy, **proxy_kwargs)


class CustomerIOException(Exception):
    pass


class KeyCapabilityError(CustomerIOException):
    """Raised by :class:`customerio.Client` when a call is refused for its key.

    Raised before the request when the key's type rules it out (a public ``pk_``
    key can't send transactional messages). Otherwise the server's 401 or 403 is
    re-raised as this error, chained from the original :class:`CustomerIOException`.

    ``capability`` is ``"track"`` or ``"transactional"``. ``status_code`` is the
    HTTP status when the server refused the request, else ``None``.
    """

    def __init__(self, capability, message, status_code=None):
        super().__init__(message)
        self.capability = capability
        self.status_code = status_code


class ClientBase:
    def __init__(self, retries=3, timeout=10, backoff_factor=0.02, use_connection_pooling=True):
        self.timeout = timeout
        self.retries = retries
        self.backoff_factor = backoff_factor
        self.use_connection_pooling = use_connection_pooling
        self._current_session = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self._current_session is not None:
            try:
                self._current_session.close()
            finally:
                self._current_session = None

    @property
    def http(self):
        if self._current_session is None:
            self._current_session = self._build_session()

        return self._current_session

    def send_request(self, method, url, data=None):
        """Dispatches the request and returns a response.

        When ``data`` is ``None`` the request is sent without a body.
        """
        return self._send_json(method, url, data, self._sanitize)

    def _send_json(self, method, url, data, sanitize):
        """Send ``data``, made ready by ``sanitize``, as in :meth:`send_request`."""
        return self._send(
            method, url, data, lambda: {"json": None if data is None else sanitize(data)}
        )

    def _send_multipart(self, method, url, fields, files):
        """Send ``fields`` and ``files`` as a ``multipart/form-data`` body.

        Errors are raised as in :meth:`send_request`; their message shows ``fields``,
        not the file contents.
        """
        return self._send(method, url, fields, lambda: {"data": fields, "files": files})

    def _send(self, method, url, data, request_body):
        """Send a request with the body arguments ``request_body()`` returns.

        A status outside 2xx raises :class:`CustomerIOException` with ``data`` in its
        message; any other failure, ``request_body()`` included, is raised as a
        :class:`CustomerIOException` chained from it.
        """

        try:
            body = request_body()
            if self.use_connection_pooling:
                response = self.http.request(
                    method,
                    url=url,
                    timeout=self.timeout,
                    **body,
                )
            else:
                with self._build_session() as http:
                    response = http.request(
                        method,
                        url=url,
                        timeout=self.timeout,
                        **body,
                    )

            result_status = response.status_code
            if result_status < 200 or result_status >= 300:
                error = CustomerIOException(f"{result_status}: {url} {data} {response.text}")
                error.status_code = result_status
                error.response = response
                raise error
            return response

        except CustomerIOException:
            raise
        except Exception as e:
            message = (
                f"Failed to receive valid response after {self.retries} retries.\n"
                f"Check system status at http://status.customer.io.\n"
                f"Last caught exception -- {type(e)}: {e}"
            )
            raise CustomerIOException(message) from e

    def _sanitize(self, data):
        return {key: self._sanitize_value(value) for key, value in data.items()}

    def _sanitize_value(self, value):
        if isinstance(value, datetime):
            return self._datetime_to_timestamp(value)
        if isinstance(value, float) and math.isnan(value):
            return None
        if isinstance(value, dict):
            return self._sanitize(value)
        if isinstance(value, (list, tuple)):
            return [self._sanitize_value(item) for item in value]
        return value

    def _datetime_to_timestamp(self, dt):
        if dt.tzinfo is not None:
            return int(dt.astimezone(timezone.utc).timestamp())
        return int(dt.replace(tzinfo=timezone.utc).timestamp())

    def _stringify_list(self, customer_ids):
        customer_string_ids = []
        for v in customer_ids:
            if isinstance(v, str):
                customer_string_ids.append(v)
            elif isinstance(v, int):
                customer_string_ids.append(str(v))
            else:
                raise CustomerIOException(f"customer_ids cannot be {type(v)}")
        return customer_string_ids

    def _build_session(self):
        session = Session()
        session.headers["User-Agent"] = f"Customer.io Python Client/{ClientVersion}"

        retry = Retry(
            total=self.retries,
            backoff_factor=self.backoff_factor,
            allowed_methods=None,
            status_forcelist=[500, 502, 503, 504],
        )
        session.mount("https://", TCPKeepAliveHTTPAdapter(max_retries=retry))

        return session
