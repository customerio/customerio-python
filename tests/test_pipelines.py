import json
import re
import unittest
from datetime import datetime, timezone
from importlib.metadata import version

import requests
import urllib3
from requests.auth import _basic_auth_str

from customerio import CustomerIOException, PipelinesClient, Regions
from customerio.regions import Region
from tests.server import HTTPSTestCase

ClientVersion = version("customerio")

# test uses a self signed certificate so disable the warning messages
urllib3.disable_warnings()

WRITE_KEY = "wk-abc-123"
US_KEY = "sk_us_0123456789ABCDEFGHIJKLMNOPQRSTUV_000000"
EU_KEY = "sk_eu_0123456789ABCDEFGHIJKLMNOPQRSTUV_000000"
PUBLIC_KEY = "pk_us_0123456789ABCDEFGHIJKLMNOPQRSTUV_000000"

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ISO_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
LIBRARY = {"name": "customerio-python", "version": ClientVersion}


class TestPipelinesClientSetup(unittest.TestCase):
    def test_defaults_to_the_us_host_with_a_write_key(self):
        client = PipelinesClient(WRITE_KEY)
        self.assertEqual(client.url, "https://cdp.customer.io/v1")
        self.assertEqual(client.region, Regions.US)
        self.assertEqual(client.write_key, WRITE_KEY)

    def test_region_selects_the_host_with_a_write_key(self):
        self.assertEqual(
            PipelinesClient(WRITE_KEY, region=Regions.US).url, "https://cdp.customer.io/v1"
        )
        self.assertEqual(
            PipelinesClient(WRITE_KEY, region=Regions.EU).url, "https://cdp-eu.customer.io/v1"
        )

    def test_region_comes_from_the_api_key(self):
        self.assertEqual(PipelinesClient(US_KEY).url, "https://cdp.customer.io/v1")
        self.assertEqual(PipelinesClient(EU_KEY).url, "https://cdp-eu.customer.io/v1")
        self.assertEqual(PipelinesClient(EU_KEY).region, Regions.EU)
        self.assertEqual(
            PipelinesClient(EU_KEY, region=Regions.EU).url, "https://cdp-eu.customer.io/v1"
        )

    def test_rejects_a_region_that_does_not_match_the_key(self):
        with self.assertRaisesRegex(
            CustomerIOException, "region us does not match the eu region of this key"
        ):
            PipelinesClient(EU_KEY, region=Regions.US)
        with self.assertRaisesRegex(
            CustomerIOException, "region eu does not match the us region of this key"
        ):
            PipelinesClient(PUBLIC_KEY, region=Regions.EU)

    def test_strips_whitespace_around_the_key(self):
        client = PipelinesClient(f"  {EU_KEY}\n")
        self.assertEqual(client.write_key, EU_KEY)
        self.assertEqual(client.url, "https://cdp-eu.customer.io/v1")

    def test_requires_a_key(self):
        for key in ("", "  ", None):
            with self.assertRaisesRegex(CustomerIOException, "write_key is required"):
                PipelinesClient(key)

    def test_rejects_an_invalid_region(self):
        with self.assertRaisesRegex(CustomerIOException, "invalid region provided"):
            PipelinesClient(WRITE_KEY, region="au")

    def test_url_overrides_the_region_host(self):
        client = PipelinesClient(WRITE_KEY, url="https://cdp.example.com/v1/")
        self.assertEqual(client.url, "https://cdp.example.com/v1")
        self.assertEqual(
            PipelinesClient(US_KEY, url="https://cdp.example.com/v1").url,
            "https://cdp.example.com/v1",
        )

    def test_requires_an_https_url_with_an_api_key(self):
        with self.assertRaisesRegex(CustomerIOException, "url must start with https://"):
            PipelinesClient(US_KEY, url="http://cdp.example.com/v1")
        with self.assertRaisesRegex(CustomerIOException, "url is not a valid URL"):
            PipelinesClient(PUBLIC_KEY, url="https://cdp.example.com:port/v1")

    def test_a_custom_region_needs_a_url(self):
        custom = Region("local", "localhost", "localhost")
        with self.assertRaisesRegex(CustomerIOException, "url is required with a custom region"):
            PipelinesClient(WRITE_KEY, region=custom)
        client = PipelinesClient(US_KEY, region=custom, url="https://localhost/v1")
        self.assertEqual(client.url, "https://localhost/v1")

    def test_rejects_a_default_context_that_is_not_a_dict(self):
        with self.assertRaisesRegex(CustomerIOException, "default_context must be a dict"):
            PipelinesClient(WRITE_KEY, default_context="ip")

    def test_sends_an_api_key_as_a_bearer_token(self):
        for key in (US_KEY, PUBLIC_KEY):
            client = PipelinesClient(key)
            request = client.http.prepare_request(
                requests.Request("POST", client.url + "/identify")
            )
            self.assertEqual(request.headers["Authorization"], f"Bearer {key}")

    def test_sends_a_write_key_with_basic_auth_and_a_blank_password(self):
        client = PipelinesClient(WRITE_KEY)
        request = client.http.prepare_request(requests.Request("POST", client.url + "/identify"))
        self.assertEqual(request.headers["Authorization"], _basic_auth_str(WRITE_KEY, ""))

    def test_strict_mode_header(self):
        self.assertEqual(
            PipelinesClient(WRITE_KEY, strict_mode=True).http.headers["X-Strict-Mode"], "1"
        )
        self.assertNotIn("X-Strict-Mode", PipelinesClient(WRITE_KEY).http.headers)


class TestPipelinesClient(HTTPSTestCase):
    """Starts server which the client connects to in the following tests"""

    def setUp(self):
        self.client = self._client(WRITE_KEY)

    def _client(self, key, **kwargs):
        host, port = self.server.server_address[0], self.server.server_port
        client = PipelinesClient(key, url=f"https://{host}:{port}/v1", **kwargs)
        # do not verify the ssl certificate as it is self signed
        # should only be done for tests
        client.http.verify = False
        self.requests = []
        client.http.hooks = dict(response=lambda resp, *args, **kwargs: self.requests.append(resp))
        return client

    def _sent(self):
        self.assertEqual(len(self.requests), 1)
        request = self.requests[0].request
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.headers["Content-Type"], "application/json")
        return request.url, json.loads(request.body.decode("utf-8")), request.headers

    def _assert_envelope(self, body):
        self.assertRegex(body["messageId"], UUID_RE)
        self.assertRegex(body["timestamp"], ISO_TIMESTAMP_RE)
        self.assertEqual(body["context"]["library"], LIBRARY)

    def test_identify(self):
        self.assertEqual(self.client.identify({"userId": "u1", "traits": {"plan": "pro"}}), {})

        url, body, headers = self._sent()
        self.assertTrue(url.endswith("/v1/identify"), url)
        self.assertEqual(headers["Authorization"], _basic_auth_str(WRITE_KEY, ""))
        self.assertEqual(body["userId"], "u1")
        self.assertEqual(body["traits"], {"plan": "pro"})
        self.assertEqual(set(body), {"userId", "traits", "messageId", "timestamp", "context"})
        self._assert_envelope(body)

    def test_identify_keeps_the_callers_message_id_timestamp_and_library(self):
        self.client.identify(
            {
                "userId": "u1",
                "messageId": "caller-msg-id",
                "timestamp": "2024-01-01T00:00:00.000Z",
                "context": {"library": {"name": "my-app", "version": "9.9.9"}},
            }
        )

        _, body, _ = self._sent()
        self.assertEqual(body["messageId"], "caller-msg-id")
        self.assertEqual(body["timestamp"], "2024-01-01T00:00:00.000Z")
        self.assertEqual(body["context"], {"library": {"name": "my-app", "version": "9.9.9"}})

    def test_a_datetime_timestamp_is_sent_as_iso_8601(self):
        self.client.track(
            {
                "userId": "u1",
                "event": "Signed Up",
                "timestamp": datetime(2024, 1, 2, 3, 4, 5, 678000, tzinfo=timezone.utc),
            }
        )

        _, body, _ = self._sent()
        self.assertEqual(body["timestamp"], "2024-01-02T03:04:05.678Z")

    def test_default_context_merges_under_the_calls_context(self):
        client = self._client(WRITE_KEY, default_context={"ip": "10.0.0.1", "locale": "en-US"})
        client.identify({"userId": "u1", "context": {"locale": "fr-FR"}})

        _, body, _ = self._sent()
        self.assertEqual(body["context"], {"ip": "10.0.0.1", "locale": "fr-FR", "library": LIBRARY})

    def test_strict_mode_sends_the_header(self):
        client = self._client(US_KEY, strict_mode=True)
        client.identify({"userId": "u1"})

        _, _, headers = self._sent()
        self.assertEqual(headers["X-Strict-Mode"], "1")
        self.assertEqual(headers["Authorization"], f"Bearer {US_KEY}")

    def test_identify_accepts_an_anonymous_id(self):
        self.client.identify({"anonymousId": "anon-1"})

        _, body, _ = self._sent()
        self.assertEqual(body["anonymousId"], "anon-1")
        self.assertNotIn("userId", body)

    def test_identify_needs_a_user_or_anonymous_id(self):
        for payload in ({}, {"userId": ""}, {"userId": "  ", "anonymousId": None}):
            with self.assertRaisesRegex(CustomerIOException, "userId or anonymousId is required"):
                self.client.identify(payload)
        with self.assertRaisesRegex(CustomerIOException, "payload must be a dict"):
            self.client.identify("u1")
        self.assertEqual(self.requests, [])

    def test_track(self):
        self.client.track({"userId": 5, "event": "Signed Up", "properties": {"plan": "pro"}})

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/track"), url)
        self.assertEqual(body["userId"], 5)
        self.assertEqual(body["event"], "Signed Up")
        self.assertEqual(body["properties"], {"plan": "pro"})
        self._assert_envelope(body)

    def test_track_validates(self):
        with self.assertRaisesRegex(CustomerIOException, "userId or anonymousId is required"):
            self.client.track({"event": "Signed Up"})
        with self.assertRaisesRegex(CustomerIOException, "event is required"):
            self.client.track({"userId": "u1"})
        self.assertEqual(self.requests, [])

    def test_page(self):
        self.client.page({"userId": "u1", "name": "Home", "properties": {"path": "/"}})

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/page"), url)
        self.assertEqual(body["name"], "Home")
        self._assert_envelope(body)

    def test_page_validates(self):
        with self.assertRaisesRegex(CustomerIOException, "userId or anonymousId is required"):
            self.client.page({"name": "Home"})

    def test_screen(self):
        self.client.screen({"userId": "u1", "name": "Settings"})

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/screen"), url)
        self.assertEqual(body["name"], "Settings")
        self._assert_envelope(body)

    def test_screen_validates(self):
        with self.assertRaisesRegex(CustomerIOException, "userId or anonymousId is required"):
            self.client.screen({"name": "Settings"})

    def test_group(self):
        self.client.group({"userId": "u1", "groupId": "g1", "traits": {"plan": "enterprise"}})

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/group"), url)
        self.assertEqual(body["groupId"], "g1")
        self.assertEqual(body["traits"], {"plan": "enterprise"})
        self._assert_envelope(body)

    def test_group_validates(self):
        with self.assertRaisesRegex(CustomerIOException, "userId or anonymousId is required"):
            self.client.group({"groupId": "g1"})
        with self.assertRaisesRegex(CustomerIOException, "groupId is required"):
            self.client.group({"userId": "u1"})

    def test_alias(self):
        self.client.alias({"userId": "u1", "previousId": "p1"})

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/alias"), url)
        self.assertEqual(body["userId"], "u1")
        self.assertEqual(body["previousId"], "p1")
        self._assert_envelope(body)

    def test_alias_validates(self):
        with self.assertRaisesRegex(CustomerIOException, "userId is required"):
            self.client.alias({"anonymousId": "a1", "previousId": "p1"})
        with self.assertRaisesRegex(CustomerIOException, "previousId is required"):
            self.client.alias({"userId": "u1"})
        with self.assertRaisesRegex(CustomerIOException, "payload must be a dict"):
            self.client.alias(None)

    def test_batch(self):
        items = [
            {"type": "identify", "userId": "u1", "traits": {"plan": "pro"}},
            {"type": "track", "userId": "u1", "event": "Signed Up"},
            {"type": "alias", "userId": "u1", "previousId": "p1"},
        ]
        self.client.batch(items)

        url, body, _ = self._sent()
        self.assertTrue(url.endswith("/v1/batch"), url)
        self.assertEqual(list(body), ["batch"])
        self.assertEqual(len(body["batch"]), 3)
        for item, entry in zip(items, body["batch"], strict=True):
            self.assertEqual(entry["type"], item["type"])
            self._assert_envelope(entry)
        self.assertNotEqual(body["batch"][0]["messageId"], body["batch"][1]["messageId"])
        # The caller's dicts are left as they were.
        self.assertNotIn("messageId", items[0])

    def test_batch_validates(self):
        for items in ([], (), None, {"type": "track"}):
            with self.assertRaisesRegex(CustomerIOException, "items is required"):
                self.client.batch(items)
        with self.assertRaisesRegex(CustomerIOException, "each item must be a dict"):
            self.client.batch([{"type": "track", "userId": "u1", "event": "X"}, "x"])
        self.assertEqual(self.requests, [])

    def test_context_must_be_a_dict(self):
        with self.assertRaisesRegex(CustomerIOException, "context must be a dict"):
            self.client.identify({"userId": "u1", "context": "x"})
        self.assertEqual(self.requests, [])
