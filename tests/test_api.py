import base64
import json
import unittest
from functools import partial
from importlib.metadata import version

import urllib3

from customerio import (
    APIClient,
    CustomerIOException,
    Regions,
    SendEmailRequest,
    SendInAppRequest,
    SendInboxMessageRequest,
    SendPushRequest,
    SendSMSRequest,
    SendWhatsAppRequest,
)
from tests.server import HTTPSTestCase

ClientVersion = version("customerio")

# test uses a self signed certificate so disable the warning messages
urllib3.disable_warnings()


class TestAPIClient(HTTPSTestCase):
    """Starts server which the client connects to in the following tests"""

    def setUp(self):
        self.client = APIClient(
            key="app_api_key",
            url=f"https://{self.server.server_address[0]}:{self.server.server_port}",
        )

        # do not verify the ssl certificate as it is self signed
        # should only be done for tests
        self.client.http.verify = False

    def _check_request(self, resp, rq, *args, **kwargs):
        request = resp.request
        self.assertEqual(request.method, rq["method"])
        self.assertEqual(json.loads(request.body.decode("utf-8")), rq["body"])
        self.assertEqual(request.headers["Authorization"], rq["authorization"])
        self.assertEqual(request.headers["Content-Type"], rq["content_type"])
        self.assertEqual(int(request.headers["Content-Length"]), len(json.dumps(rq["body"])))
        self.assertTrue(
            request.url.endswith(rq["url_suffix"]),
            "url: {} expected suffix: {}".format(request.url, rq["url_suffix"]),
        )

    def test_client_setup(self):
        client = APIClient(key="app_api_key")
        self.assertEqual(client.url, f"https://{Regions.US.api_host}")

        client = APIClient(key="app_api_key", region=Regions.US)
        self.assertEqual(client.url, f"https://{Regions.US.api_host}")

        client = APIClient(key="app_api_key", region=Regions.EU)
        self.assertEqual(client.url, f"https://{Regions.EU.api_host}")

        self.assertEqual(
            self.client.http.headers["User-Agent"], f"Customer.io Python Client/{ClientVersion}"
        )

        # Raises an exception when an invalid region is passed in
        with self.assertRaises(CustomerIOException):
            APIClient(key="app_api_key", region="au")

    def test_send_email(self):
        data = "1,2,3"
        expected = base64.b64encode(bytes(data, "utf-8")).decode()

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/email",
                    "body": {
                        "identifiers": {"id": "customer_1"},
                        "transactional_message_id": 100,
                        "subject": "transactional message",
                        "attachments": {"sample.csv": expected},
                    },
                },
            )
        )

        email = SendEmailRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
            subject="transactional message",
        )
        email.attach("sample.csv", data)

        self.client.send_email(email)

    def test_send_push(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/push",
                    "body": {
                        "identifiers": {"id": "customer_1"},
                        "transactional_message_id": 100,
                        "title": "transactional push message",
                        "message": "push message content",
                    },
                },
            )
        )

        push = SendPushRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
            title="transactional push message",
            message="push message content",
        )

        self.client.send_push(push)

    def test_send_sms(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/sms",
                    "body": {"identifiers": {"id": "customer_1"}, "transactional_message_id": 100},
                },
            )
        )

        sms = SendSMSRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
        )

        self.client.send_sms(sms)

    def test_send_whatsapp(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/whatsapp",
                    "body": {
                        "identifiers": {"id": "customer_1"},
                        "transactional_message_id": 100,
                        "to": "+15551234567",
                        "tracked": True,
                    },
                },
            )
        )

        whatsapp = SendWhatsAppRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
            to="+15551234567",
            tracked=True,
        )

        self.client.send_whatsapp(whatsapp)

    def test_send_inbox_message(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/inbox_message",
                    "body": {"identifiers": {"id": "customer_1"}, "transactional_message_id": 100},
                },
            )
        )

        inbox_message = SendInboxMessageRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
        )

        self.client.send_inbox_message(inbox_message)

    def test_send_in_app(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/send/in_app",
                    "body": {"identifiers": {"id": "customer_1"}, "transactional_message_id": 100},
                },
            )
        )

        in_app = SendInAppRequest(
            identifiers={"id": "customer_1"},
            transactional_message_id=100,
        )

        self.client.send_in_app(in_app)

    def test_create_import(self):
        import_data = {
            "name": "Device tokens",
            "data_file_url": "https://example.com/devices.csv",
            "type": "device",
            "identifier": "id",
        }

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/imports",
                    "body": {"import": import_data},
                },
            )
        )

        self.client.create_import(import_data)

    def test_create_import_requires_fields(self):
        with self.assertRaises(CustomerIOException):
            self.client.create_import({"name": "Device tokens", "type": "device"})

        with self.assertRaises(CustomerIOException):
            self.client.create_import(
                {"name": "Device tokens", "data_file_url": "https://example.com/devices.csv"}
            )

        with self.assertRaises(CustomerIOException):
            self.client.create_import("https://example.com/devices.csv")

    def test_get_import(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "GET")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/imports/15"),
                f"url: {request.url} expected suffix: /v1/imports/15",
            )

        self.client.http.hooks = dict(response=check_request)

        self.assertEqual(self.client.get_import(15), {})
        self.assertEqual(len(requests_seen), 1)

    def test_get_import_requires_id(self):
        with self.assertRaises(CustomerIOException):
            self.client.get_import(None)

        with self.assertRaises(CustomerIOException):
            self.client.get_import("")

    def _expect_get(self, url_suffix):
        """Checks the next requests are body-less GETs to ``url_suffix``; returns them."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "GET")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith(url_suffix),
                f"url: {request.url} expected suffix: {url_suffix}",
            )

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_list_transactional_messages(self):
        seen = self._expect_get("/v1/transactional")
        self.assertEqual(self.client.list_transactional_messages(), {})
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message(self):
        seen = self._expect_get("/v1/transactional/3")
        self.assertEqual(self.client.get_transactional_message(3), {})
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_contents(self):
        seen = self._expect_get("/v1/transactional/3/contents")
        self.assertEqual(self.client.get_transactional_message_contents(3), {})
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_content(self):
        seen = self._expect_get("/v1/transactional/3/contents/139")
        self.assertEqual(self.client.get_transactional_message_content(3, 139), {})
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_language(self):
        seen = self._expect_get("/v1/transactional/3/language/pt-BR")
        self.assertEqual(self.client.get_transactional_message_language(3, "pt-BR"), {})

        # An empty language selects the default language.
        self._expect_get("/v1/transactional/3/language/")
        self.client.get_transactional_message_language(3, "")
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_deliveries(self):
        seen = self._expect_get("/v1/transactional/3/messages")
        self.client.get_transactional_message_deliveries(3)

        self._expect_get(
            "/v1/transactional/3/messages?start=abc%3D&limit=10&metric=delivered&state=sent"
            "&start_ts=1700000000&end_ts=1700086400&get_tracked_responses=true"
        )
        self.client.get_transactional_message_deliveries(
            3,
            start="abc=",
            limit=10,
            metric="delivered",
            state="sent",
            start_ts=1700000000,
            end_ts=1700086400,
            get_tracked_responses=True,
        )
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_metrics(self):
        seen = self._expect_get("/v1/transactional/3/metrics?period=weeks&steps=4")
        self.assertEqual(
            self.client.get_transactional_message_metrics(3, period="weeks", steps=4), {}
        )
        self.assertEqual(len(seen), 1)

    def test_get_transactional_message_link_metrics(self):
        seen = self._expect_get("/v1/transactional/3/metrics/links?period=days&unique=false")
        self.client.get_transactional_message_link_metrics(3, period="days", unique=False)
        self.assertEqual(len(seen), 1)

    def test_update_transactional_message_content(self):
        content = {"subject": "Welcome", "body": "<p>Hello</p>"}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/transactional/3/content/139",
                    "body": content,
                },
            )
        )

        self.assertEqual(self.client.update_transactional_message_content(3, 139, content), {})

    def test_update_transactional_message_language(self):
        content = {"subject": "Bienvenue"}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/transactional/3/language/fr",
                    "body": content,
                },
            )
        )

        self.assertEqual(self.client.update_transactional_message_language(3, "fr", content), {})

    def test_transactional_message_methods_require_ids(self):
        for transactional_id in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.get_transactional_message(transactional_id)
            with self.assertRaises(CustomerIOException):
                self.client.get_transactional_message_deliveries(transactional_id)

        with self.assertRaises(CustomerIOException):
            self.client.get_transactional_message_content(3, None)
        with self.assertRaises(CustomerIOException):
            self.client.get_transactional_message_language(3, None)
        with self.assertRaises(CustomerIOException):
            self.client.update_transactional_message_content(3, "", {"body": "x"})
        with self.assertRaises(CustomerIOException):
            self.client.update_transactional_message_content(3, 139, "body")
        with self.assertRaises(CustomerIOException):
            self.client.update_transactional_message_language(3, "fr", None)

    def test_send_request_optional_fields(self):
        base = {"transactional_message_id": "welcome", "identifiers": {"id": "customer_1"}}

        email = SendEmailRequest(**base, auto_create=True)
        self.assertEqual(email._to_dict(), base | {"auto_create": True})

        push = SendPushRequest(**base, platform="ios", auto_create=True)
        self.assertEqual(push._to_dict(), base | {"platform": "ios", "auto_create": True})

        sms = SendSMSRequest(**base, _from="+15550000000", tracked=False, auto_create=True)
        self.assertEqual(
            sms._to_dict(),
            base | {"from": "+15550000000", "tracked": False, "auto_create": True},
        )

        whatsapp = SendWhatsAppRequest(**base, _from="+15550000000")
        self.assertEqual(whatsapp._to_dict(), base | {"from": "+15550000000"})

        inbox = SendInboxMessageRequest(**base, to="customer_2", auto_create=True)
        self.assertEqual(inbox._to_dict(), base | {"to": "customer_2", "auto_create": True})

        in_app = SendInAppRequest(**base, auto_create=True)
        self.assertEqual(in_app._to_dict(), base | {"auto_create": True})

        # Unset fields stay out of the payload.
        for request in (
            SendEmailRequest(**base),
            SendPushRequest(**base),
            SendSMSRequest(**base),
            SendWhatsAppRequest(**base),
            SendInboxMessageRequest(**base),
            SendInAppRequest(**base),
        ):
            self.assertEqual(request._to_dict(), base)


if __name__ == "__main__":
    unittest.main()
