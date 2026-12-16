import base64
import io
import json
import unittest
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import HTTP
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
    TriggerBroadcastRequest,
    TriggerNewsletterRequest,
)
from tests.server import (
    AUDIT_LOG,
    AUDIT_LOG_PAGE,
    LIVE_NOTIFICATION,
    WORKSPACES,
    HTTPSTestCase,
)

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

    def _required_send_cases(self):
        """Each send that needs ``transactional_message_id`` and ``identifiers``.

        Gives the method, its request class, its path and the order the API checks
        the two fields in.
        """
        tmid_first = ("transactional_message_id", "identifiers")
        identifiers_first = ("identifiers", "transactional_message_id")
        return [
            (self.client.send_push, SendPushRequest, "push", tmid_first),
            (self.client.send_sms, SendSMSRequest, "sms", tmid_first),
            (self.client.send_whatsapp, SendWhatsAppRequest, "whatsapp", tmid_first),
            (
                self.client.send_inbox_message,
                SendInboxMessageRequest,
                "inbox_message",
                identifiers_first,
            ),
            (self.client.send_in_app, SendInAppRequest, "in_app", identifiers_first),
        ]

    def _assert_refused(self, message, call, *args):
        with self.assertRaises(CustomerIOException) as raised:
            call(*args)
        self.assertEqual(str(raised.exception), message)

    def test_sends_require_transactional_message_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        message = 'Missing required field: "transactional_message_id"'
        for send, request_class, _, _ in self._required_send_cases():
            self._assert_refused(message, send, request_class(identifiers={"id": "customer_1"}))
            self._assert_refused(message, send, {"identifiers": {"id": "customer_1"}})
            self._assert_refused(
                message,
                send,
                {"identifiers": {"id": "customer_1"}, "transactional_message_id": None},
            )
        self.assertEqual(requests_seen, [])

    def test_sends_require_identifiers(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        message = 'Missing required field: "identifiers".'
        for send, request_class, _, _ in self._required_send_cases():
            self._assert_refused(message, send, request_class(transactional_message_id=100))
            self._assert_refused(message, send, {"transactional_message_id": "welcome"})
            self._assert_refused(
                message, send, {"transactional_message_id": 100, "identifiers": None}
            )
        self.assertEqual(requests_seen, [])

    def test_sends_missing_both_fields_name_the_one_the_api_checks_first(self):
        messages = {
            "transactional_message_id": 'Missing required field: "transactional_message_id"',
            "identifiers": 'Missing required field: "identifiers".',
        }
        for send, request_class, _, order in self._required_send_cases():
            self._assert_refused(messages[order[0]], send, request_class())
            self._assert_refused(messages[order[0]], send, {})

    def test_send_dicts_with_both_fields_send_the_same_body(self):
        for send, _, path, _ in self._required_send_cases():
            body = {
                "transactional_message_id": "welcome",
                "identifiers": {"email": "person@example.com"},
                "message_data": {"order": 1001},
                "auto_create": True,
            }
            seen = self._expect_post(f"/v1/send/{path}", dict(body))
            send(body)
            self.assertEqual(len(seen), 1)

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

    def test_create_import_requires_name(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        import_data = {"data_file_url": "https://example.com/devices.csv", "type": "device"}
        for name in ({}, {"name": None}, {"name": ""}):
            self._assert_refused(
                "name must be a non-empty string",
                self.client.create_import,
                import_data | name,
            )
        self.assertEqual(requests_seen, [])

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
            "/v1/transactional/3/messages?start=abc%3D&limit=10&metric=delivered"
            "&start_ts=1700000000&end_ts=1700086400&get_tracked_responses=true"
        )
        self.client.get_transactional_message_deliveries(
            3,
            start="abc=",
            limit=10,
            metric="delivered",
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

        push = SendPushRequest(**base, auto_create=True)
        self.assertEqual(push._to_dict(), base | {"auto_create": True})

        sms = SendSMSRequest(**base, _from="+15550000000", tracked=False, auto_create=True)
        self.assertEqual(
            sms._to_dict(),
            base | {"from": "+15550000000", "tracked": False, "auto_create": True},
        )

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

    def test_list_broadcasts(self):
        seen = self._expect_get("/v1/broadcasts")
        self.assertEqual(self.client.list_broadcasts(), {})
        self.assertEqual(len(seen), 1)

    def test_get_broadcast(self):
        seen = self._expect_get("/v1/broadcasts/7")
        self.assertEqual(self.client.get_broadcast(7), {})
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_actions(self):
        seen = self._expect_get("/v1/broadcasts/7/actions")
        self.assertEqual(self.client.get_broadcast_actions(7), {})

        self._expect_get("/v1/broadcasts/7/actions?start=abc%3D&limit=5&sort=desc")
        self.client.get_broadcast_actions(7, start="abc=", limit=5, sort="desc")
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_action(self):
        seen = self._expect_get("/v1/broadcasts/7/actions/21")
        self.assertEqual(self.client.get_broadcast_action(7, 21), {})
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_action_language(self):
        seen = self._expect_get("/v1/broadcasts/7/actions/21/language/pt-BR")
        self.assertEqual(self.client.get_broadcast_action_language(7, 21, "pt-BR"), {})

        # An empty language selects the default language.
        self._expect_get("/v1/broadcasts/7/actions/21/language/")
        self.client.get_broadcast_action_language(7, 21, "")
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_action_metrics(self):
        seen = self._expect_get("/v1/broadcasts/7/actions/21/metrics?period=weeks&steps=4")
        self.client.get_broadcast_action_metrics(7, 21, period="weeks", steps=4)
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_action_metrics_links(self):
        seen = self._expect_get("/v1/broadcasts/7/actions/21/metrics/links?period=days&steps=2")
        self.client.get_broadcast_action_metrics_links(7, 21, period="days", steps=2)

        self._expect_get("/v1/broadcasts/7/actions/21/metrics/links?unique=true")
        self.client.get_broadcast_action_metrics_links(7, 21, unique=True)
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_messages(self):
        seen = self._expect_get("/v1/broadcasts/7/messages")
        self.client.get_broadcast_messages(7)

        self._expect_get(
            "/v1/broadcasts/7/messages?start=abc%3D&limit=10&metric=opened&type=email"
            "&start_ts=1700000000&end_ts=1700086400&get_tracked_responses=false"
        )
        self.client.get_broadcast_messages(
            7,
            start="abc=",
            limit=10,
            metric="opened",
            type="email",
            start_ts=1700000000,
            end_ts=1700086400,
            get_tracked_responses=False,
        )
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_metrics(self):
        seen = self._expect_get("/v1/broadcasts/7/metrics?period=months&steps=3&type=push")
        self.client.get_broadcast_metrics(7, period="months", steps=3, type="push")
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_metrics_links(self):
        seen = self._expect_get("/v1/broadcasts/7/metrics/links?unique=true")
        self.client.get_broadcast_metrics_links(7, unique=True)
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_triggers(self):
        seen = self._expect_get("/v1/broadcasts/7/triggers")
        self.assertEqual(self.client.get_broadcast_triggers(7), {})

        self._expect_get("/v1/broadcasts/7/triggers?start=42&limit=5")
        self.client.get_broadcast_triggers(7, start=42, limit=5)
        self.assertEqual(len(seen), 1)

    def test_update_broadcast_action(self):
        content = {"subject": "Welcome", "body": "<p>Hello</p>", "sending_state": "draft"}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/broadcasts/7/actions/21",
                    "body": content,
                },
            )
        )

        self.assertEqual(self.client.update_broadcast_action(7, 21, content), {})

    def test_update_broadcast_action_language(self):
        content = {"subject": "Bienvenue"}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/broadcasts/7/actions/21/language/pt-BR",
                    "body": content,
                },
            )
        )

        self.assertEqual(self.client.update_broadcast_action_language(7, 21, "pt-BR", content), {})

    def test_broadcast_methods_require_ids(self):
        for broadcast_id in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.get_broadcast(broadcast_id)
            with self.assertRaises(CustomerIOException):
                self.client.get_broadcast_messages(broadcast_id)

        with self.assertRaises(CustomerIOException):
            self.client.get_broadcast_action(7, None)
        with self.assertRaises(CustomerIOException):
            self.client.get_broadcast_action_metrics(7, "")
        with self.assertRaises(CustomerIOException):
            self.client.get_broadcast_action_language(7, 21, None)
        with self.assertRaises(CustomerIOException):
            self.client.update_broadcast_action(7, "", {"body": "x"})
        with self.assertRaises(CustomerIOException):
            self.client.update_broadcast_action(7, 21, "body")
        with self.assertRaises(CustomerIOException):
            self.client.update_broadcast_action_language(7, 21, None, {"body": "x"})
        with self.assertRaises(CustomerIOException):
            self.client.update_broadcast_action_language(7, 21, "fr", None)

    def test_get_customers_by_email(self):
        seen = self._expect_get("/v1/customers?email=jane%2Bnews%40example.com")
        self.assertEqual(self.client.get_customers_by_email("jane+news@example.com"), {})
        self.assertEqual(len(seen), 1)

    def test_search_customers(self):
        search = {"and": [{"segment": {"id": 4}}]}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/customers",
                    "body": {"filter": search},
                },
            )
        )
        self.assertEqual(self.client.search_customers(search), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/customers?start=MDox&limit=100",
                    "body": {"filter": search},
                },
            )
        )
        self.client.search_customers(search, start="MDox", limit=100)

    def test_get_customers_attributes(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/customers/attributes",
                    "body": {"ids": ["1", "2"]},
                },
            )
        )
        self.assertEqual(self.client.get_customers_attributes(["1", 2]), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/customers/attributes?id_type=email",
                    "body": {"ids": ["jane@example.com"]},
                },
            )
        )
        self.client.get_customers_attributes(["jane@example.com"], id_type="email")

    def test_get_customer_attributes(self):
        seen = self._expect_get("/v1/customers/a%2Fb/attributes")
        self.assertEqual(self.client.get_customer_attributes("a/b"), {})

        self._expect_get("/v1/customers/jane%40example.com/attributes?id_type=email")
        self.client.get_customer_attributes("jane@example.com", id_type="email")
        self.assertEqual(len(seen), 1)

    def test_get_customer_activities(self):
        seen = self._expect_get("/v1/customers/5/activities")
        self.assertEqual(self.client.get_customer_activities(5), {})

        self._expect_get(
            "/v1/customers/5/activities?id_type=cio_id&start=12&limit=20&type=event&name=purchase"
        )
        self.client.get_customer_activities(
            5, id_type="cio_id", start="12", limit=20, type="event", name="purchase"
        )
        self.assertEqual(len(seen), 1)

    def test_get_customer_messages(self):
        seen = self._expect_get("/v1/customers/5/messages")
        self.assertEqual(self.client.get_customer_messages(5), {})

        self._expect_get(
            "/v1/customers/5/messages?id_type=id&start=abc%3D&limit=10"
            "&start_ts=1700000000&end_ts=1700086400"
        )
        self.client.get_customer_messages(
            5, id_type="id", start="abc=", limit=10, start_ts=1700000000, end_ts=1700086400
        )
        self.assertEqual(len(seen), 1)

    def test_get_customer_relationships(self):
        seen = self._expect_get("/v1/customers/5/relationships")
        self.assertEqual(self.client.get_customer_relationships(5), {})

        self._expect_get("/v1/customers/5/relationships?id_type=email&start=MToy&limit=5")
        self.client.get_customer_relationships(5, id_type="email", start="MToy", limit=5)
        self.assertEqual(len(seen), 1)

    def test_get_customer_segments(self):
        seen = self._expect_get("/v1/customers/5/segments")
        self.assertEqual(self.client.get_customer_segments(5), {})

        self._expect_get("/v1/customers/5/segments?id_type=cio_id")
        self.client.get_customer_segments(5, id_type="cio_id")
        self.assertEqual(len(seen), 1)

    def test_get_customer_subscription_preferences(self):
        seen = self._expect_get("/v1/customers/5/subscription_preferences")
        self.assertEqual(self.client.get_customer_subscription_preferences(5), {})

        self._expect_get("/v1/customers/5/subscription_preferences?id_type=id&language=pt-BR")
        self.client.get_customer_subscription_preferences(5, id_type="id", language="pt-BR")
        self.assertEqual(len(seen), 1)

    def test_get_customer_optouts(self):
        seen = self._expect_get("/v1/customers/5/optouts")
        self.assertEqual(self.client.get_customer_optouts(5), {})
        self.assertEqual(len(seen), 1)

    def test_list_optouts(self):
        seen = self._expect_get("/v1/optouts")
        self.assertEqual(self.client.list_optouts(), {})
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

        self._expect_get("/v1/optouts?from=%2B15551234567&start=MTox&limit=500")
        self.client.list_optouts(from_="+15551234567", start="MTox", limit=500)

        self._expect_get("/v1/optouts?limit=1")
        self.client.list_optouts(limit=1)

        with self.assertRaises(TypeError):
            self.client.list_optouts("+15551234567")

    def test_customer_methods_require_ids(self):
        for customer_id in (None, ""):
            for method in (
                self.client.get_customer_attributes,
                self.client.get_customer_activities,
                self.client.get_customer_messages,
                self.client.get_customer_relationships,
                self.client.get_customer_segments,
                self.client.get_customer_subscription_preferences,
                self.client.get_customer_optouts,
            ):
                with self.assertRaises(CustomerIOException):
                    method(customer_id)

        for email in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.get_customers_by_email(email)
        for search in (None, {}, "segment"):
            with self.assertRaises(CustomerIOException):
                self.client.search_customers(search)
        for ids in (None, [], "1"):
            with self.assertRaises(CustomerIOException):
                self.client.get_customers_attributes(ids)
        with self.assertRaises(CustomerIOException):
            self.client.get_customers_attributes([{"id": "1"}])

    def test_list_segments(self):
        seen = self._expect_get("/v1/segments")
        self.assertEqual(self.client.list_segments(), {})
        self.assertEqual(len(seen), 1)

    def test_get_segment(self):
        seen = self._expect_get("/v1/segments/4")
        self.assertEqual(self.client.get_segment(4), {})
        self.assertEqual(len(seen), 1)

    def test_get_segment_customer_count(self):
        seen = self._expect_get("/v1/segments/4/customer_count")
        self.assertEqual(self.client.get_segment_customer_count("4"), {})
        self.assertEqual(len(seen), 1)

    def test_get_segment_membership(self):
        seen = self._expect_get("/v1/segments/4/membership")
        self.assertEqual(self.client.get_segment_membership(4), {})

        self._expect_get("/v1/segments/4/membership?start=MTIz&limit=500")
        self.client.get_segment_membership(4, start="MTIz", limit=500)
        self.assertEqual(len(seen), 1)

    def test_get_segment_used_by(self):
        seen = self._expect_get("/v1/segments/4/used_by")
        self.assertEqual(self.client.get_segment_used_by(4), {})
        self.assertEqual(len(seen), 1)

    def test_segment_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for segment_id in (None, ""):
            for method in (
                self.client.get_segment,
                self.client.get_segment_customer_count,
                self.client.get_segment_membership,
                self.client.get_segment_used_by,
            ):
                with self.assertRaises(CustomerIOException):
                    method(segment_id)
        self.assertEqual(requests_seen, [])

    def test_create_segment(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/segments",
                    "body": {"segment": {"name": "VIPs", "description": "Top buyers"}},
                },
            )
        )
        self.assertEqual(self.client.create_segment("VIPs", description="Top buyers"), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/segments",
                    "body": {"segment": {"name": "VIPs"}},
                },
            )
        )
        self.assertEqual(self.client.create_segment("VIPs"), {})

    def test_create_segment_requires_name(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for name in (None, "", 5):
            with self.assertRaises(CustomerIOException):
                self.client.create_segment(name)
        self.assertEqual(requests_seen, [])

    def test_delete_segment(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "DELETE")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/segments/4"),
                f"url: {request.url} expected suffix: /v1/segments/4",
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.delete_segment(4))
        self.assertEqual(len(requests_seen), 1)

    def test_delete_segment_requires_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for segment_id in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.delete_segment(segment_id)
        self.assertEqual(requests_seen, [])

    def test_list_exports(self):
        seen = self._expect_get("/v1/exports")
        self.assertEqual(self.client.list_exports(), {})
        self.assertEqual(len(seen), 1)

    def test_get_export(self):
        seen = self._expect_get("/v1/exports/110")
        self.assertEqual(self.client.get_export(110), {})
        self.assertEqual(len(seen), 1)

    def test_download_export(self):
        seen = self._expect_get("/v1/exports/110/download")
        self.assertEqual(self.client.download_export("110"), {})
        self.assertEqual(len(seen), 1)

    def test_export_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for export_id in (None, ""):
            for method in (self.client.get_export, self.client.download_export):
                with self.assertRaises(CustomerIOException):
                    method(export_id)
        self.assertEqual(requests_seen, [])

    def test_create_customers_export(self):
        filters = {"and": [{"segment": {"id": 3}}]}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/exports/customers",
                    "body": {"filters": filters},
                },
            )
        )
        self.assertEqual(self.client.create_customers_export(filters), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/exports/customers",
                    "body": {"filters": filters, "attributes": ["email", "plan"]},
                },
            )
        )
        self.client.create_customers_export(filters, attributes=["email", "plan"])

    def test_create_customers_export_requires_filters(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for filters in (None, {}, [{"segment": {"id": 3}}]):
            with self.assertRaises(CustomerIOException):
                self.client.create_customers_export(filters)
        self.assertEqual(requests_seen, [])

    def test_create_deliveries_export(self):
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/exports/deliveries",
                    "body": {"campaign_id": 46},
                },
            )
        )
        self.assertEqual(self.client.create_deliveries_export(campaign_id=46), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/exports/deliveries",
                    "body": {
                        "newsletter_id": 999,
                        "campaign_id": 46,
                        "action_id": 77,
                        "template_id": 5,
                        "transactional_message_id": 22,
                        "start": 1517529600,
                        "end": 1517702400,
                        "attributes": ["email"],
                        "metric": "delivered",
                        "drafts": False,
                    },
                },
            )
        )
        self.client.create_deliveries_export(
            newsletter_id=999,
            campaign_id=46,
            action_id=77,
            template_id=5,
            transactional_message_id=22,
            start=1517529600,
            end=1517702400,
            attributes=["email"],
            metric="delivered",
            drafts=False,
        )

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/exports/deliveries",
                    "body": {},
                },
            )
        )
        self.client.create_deliveries_export()

    def test_create_deliveries_export_takes_keywords_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        with self.assertRaises(TypeError):
            self.client.create_deliveries_export(999)
        self.assertEqual(requests_seen, [])

    def test_list_object_types(self):
        seen = self._expect_get("/v1/object_types")
        self.assertEqual(self.client.list_object_types(), {})
        self.assertEqual(len(seen), 1)

    def test_find_objects(self):
        condition = {"object_attribute": {"field": "name", "operator": "exists", "type_id": "1"}}
        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/objects",
                    "body": {"object_type_id": "1", "filter": condition},
                },
            )
        )
        self.assertEqual(self.client.find_objects(1, condition), {})

        self.client.http.hooks = dict(
            response=partial(
                self._check_request,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/objects?start=MDoxMA%3D%3D&limit=100",
                    "body": {"object_type_id": "2", "filter": {"not": condition}},
                },
            )
        )
        self.client.find_objects("2", {"not": condition}, start="MDoxMA==", limit=100)

    def test_find_objects_requires_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        condition = {"object_attribute": {"field": "name", "operator": "exists", "type_id": "1"}}
        for object_type_id in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.find_objects(object_type_id, condition)
        for search in (None, {}, [condition]):
            with self.assertRaises(CustomerIOException):
                self.client.find_objects(1, search)
        self.assertEqual(requests_seen, [])

    def test_get_object_attributes(self):
        seen = self._expect_get("/v1/objects/1/acme%2Fwest/attributes")
        self.assertEqual(self.client.get_object_attributes(1, "acme/west"), {})

        self._expect_get("/v1/objects/1/ob020101/attributes?id_type=cio_object_id")
        self.client.get_object_attributes("1", "ob020101", id_type="cio_object_id")
        self.assertEqual(len(seen), 1)

    def test_get_object_relationships(self):
        seen = self._expect_get("/v1/objects/1/acme/relationships")
        self.assertEqual(self.client.get_object_relationships(1, "acme"), {})

        self._expect_get("/v1/objects/1/acme/relationships?id_type=object_id&start=NTA%3D&limit=20")
        self.client.get_object_relationships(1, "acme", id_type="object_id", start="NTA=", limit=20)
        self.assertEqual(len(seen), 1)

    def test_object_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            for method in (self.client.get_object_attributes, self.client.get_object_relationships):
                with self.assertRaises(CustomerIOException):
                    method(missing, "acme")
                with self.assertRaises(CustomerIOException):
                    method(1, missing)
        self.assertEqual(requests_seen, [])

    def test_list_activities(self):
        seen = self._expect_get("/v1/activities")
        self.assertEqual(self.client.list_activities(), {})

        self._expect_get(
            "/v1/activities?start=12&limit=20&type=event&name=purchase"
            "&deleted=true&customer_id=jane%40example.com&id_type=email"
        )
        self.client.list_activities(
            start="12",
            limit=20,
            type="event",
            name="purchase",
            deleted=True,
            customer_id="jane@example.com",
            id_type="email",
        )

        self._expect_get("/v1/activities?deleted=false&customer_id=5")
        self.client.list_activities(deleted=False, customer_id=5)
        self.assertEqual(len(seen), 1)

    def test_list_activities_takes_keywords_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        with self.assertRaises(TypeError):
            self.client.list_activities("12")
        self.assertEqual(requests_seen, [])

    def test_list_messages(self):
        seen = self._expect_get("/v1/messages")
        self.assertEqual(self.client.list_messages(), {})

        self._expect_get(
            "/v1/messages?start=djJhYmM%3D&limit=20&type=email&metric=delivered"
            "&drafts=true&campaign_id=3&start_ts=1700000000&end_ts=1700086400"
            "&get_tracked_responses=true"
        )
        self.client.list_messages(
            start="djJhYmM=",
            limit=20,
            type="email",
            metric="delivered",
            drafts=True,
            campaign_id=3,
            start_ts=1700000000,
            end_ts=1700086400,
            get_tracked_responses=True,
        )

        self._expect_get("/v1/messages?drafts=false&newsletter_id=7")
        self.client.list_messages(drafts=False, newsletter_id=7)

        self._expect_get("/v1/messages?action_id=215&get_tracked_responses=false")
        self.client.list_messages(action_id="215", get_tracked_responses=False)
        self.assertEqual(len(seen), 1)

    def test_list_messages_takes_keywords_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        with self.assertRaises(TypeError):
            self.client.list_messages("djJhYmM=")
        self.assertEqual(requests_seen, [])

    def test_get_message(self):
        seen = self._expect_get("/v1/messages/ag1q6QWq6QUBAAF4_CGoeVX7mFkDbRFu7ek%3D")
        self.assertEqual(self.client.get_message("ag1q6QWq6QUBAAF4_CGoeVX7mFkDbRFu7ek="), {})

        self._expect_get("/v1/messages/a%2Fb%2Bc%3D?get_tracked_responses=true")
        self.client.get_message("a/b+c=", get_tracked_responses=True)

        self._expect_get("/v1/messages/abc?get_tracked_responses=false")
        self.client.get_message("abc", get_tracked_responses=False)
        self.assertEqual(len(seen), 1)

    def test_get_message_takes_options_by_keyword_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        with self.assertRaises(TypeError):
            self.client.get_message("abc", True)
        self.assertEqual(requests_seen, [])

    def test_get_archived_message(self):
        seen = self._expect_get("/v1/messages/a%2Fb%2Bc%3D/archived_message")
        self.assertEqual(self.client.get_archived_message("a/b+c="), {})
        self.assertEqual(len(seen), 1)

    def test_message_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for message_id in (None, ""):
            for method in (self.client.get_message, self.client.get_archived_message):
                with self.assertRaises(CustomerIOException):
                    method(message_id)
        self.assertEqual(requests_seen, [])

    def test_list_snippets(self):
        seen = self._expect_get("/v1/snippets")
        self.assertEqual(self.client.list_snippets(), {})
        self.assertEqual(len(seen), 1)

    def test_create_snippet(self):
        requests_seen = []
        value = "<p>Thanks for reading, {{ customer.first_name }}</p>"

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/snippets",
                    "body": {"name": "footer", "value": value},
                },
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.create_snippet("footer", value), {})
        self.assertEqual(len(requests_seen), 1)

    def test_update_snippet(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/snippets",
                    "body": {"name": "footer", "value": "<p>Thanks for reading</p>"},
                },
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.update_snippet("footer", "<p>Thanks for reading</p>"), {})
        self.assertEqual(len(requests_seen), 1)

    def test_snippet_writes_require_name_and_value(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for method in (self.client.create_snippet, self.client.update_snippet):
            for bad in (None, "", 5):
                with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
                    method(bad, "value")
                with self.assertRaisesRegex(CustomerIOException, "^value is required$"):
                    method("footer", bad)
        self.assertEqual(requests_seen, [])

    def test_delete_snippet(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "DELETE")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/snippets/order%20footer%2Fv2%3F"),
                f"url: {request.url} expected suffix: /v1/snippets/order%20footer%2Fv2%3F",
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.delete_snippet("order footer/v2?"))
        self.assertEqual(len(requests_seen), 1)

    def test_delete_snippet_in_use(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.delete_snippet("in use")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_delete_snippet_requires_name(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for name in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.delete_snippet(name)
        self.assertEqual(requests_seen, [])

    def test_list_reporting_webhooks(self):
        seen = self._expect_get("/v1/reporting_webhooks")
        self.assertEqual(self.client.list_reporting_webhooks(), {})
        self.assertEqual(len(seen), 1)

    def test_get_reporting_webhook(self):
        seen = self._expect_get("/v1/reporting_webhooks/12")
        self.assertEqual(self.client.get_reporting_webhook(12), {})
        self._expect_get("/v1/reporting_webhooks/12")
        self.assertEqual(self.client.get_reporting_webhook("12"), {})
        self.assertEqual(len(seen), 1)

    def test_create_reporting_webhook(self):
        requests_seen = []
        webhook = {
            "name": "Deliveries",
            "endpoint": "https://example.com/hook",
            "events": ["email_delivered", "email_bounced"],
            "disabled": True,
            "full_resolution": False,
            "with_content": True,
        }

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/reporting_webhooks",
                    "body": webhook,
                },
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.create_reporting_webhook(webhook), {})
        self.assertEqual(len(requests_seen), 1)

    def test_create_reporting_webhook_requires_endpoint(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for webhook in (None, "https://example.com/hook", [("endpoint", "x")]):
            with self.assertRaisesRegex(CustomerIOException, "^webhook is required$"):
                self.client.create_reporting_webhook(webhook)
        for endpoint in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^endpoint is required$"):
                self.client.create_reporting_webhook({"endpoint": endpoint, "name": "n"})
        with self.assertRaisesRegex(CustomerIOException, "^endpoint is required$"):
            self.client.create_reporting_webhook({"name": "n", "events": ["email_sent"]})
        self.assertEqual(requests_seen, [])

    def test_update_reporting_webhook(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/reporting_webhooks/12",
                    "body": {"name": "Bounces", "events": ["email_bounced"]},
                },
            )

        self.client.http.hooks = dict(response=check_request)
        updates = {"name": "Bounces", "events": ["email_bounced"]}
        self.assertEqual(self.client.update_reporting_webhook(12, updates), {})
        self.assertEqual(len(requests_seen), 1)

    def test_update_reporting_webhook_requires_updates(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for updates in (None, "disabled", [("disabled", True)]):
            with self.assertRaisesRegex(CustomerIOException, "^updates is required$"):
                self.client.update_reporting_webhook(12, updates)
        self.assertEqual(requests_seen, [])

    def test_delete_reporting_webhook(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "DELETE")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/reporting_webhooks/12"),
                f"url: {request.url} expected suffix: /v1/reporting_webhooks/12",
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.delete_reporting_webhook(12))
        self.assertEqual(len(requests_seen), 1)

    def test_delete_reporting_webhook_empty_200(self):
        statuses = []
        self.client.http.hooks = dict(
            response=lambda resp, *a, **k: statuses.append(resp.status_code)
        )
        self.assertIsNone(self.client.delete_reporting_webhook("200"))
        self.assertEqual(statuses, [200])

    def test_delete_reporting_webhook_not_found(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.delete_reporting_webhook(404)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_reporting_webhook_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for webhook_id in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^webhook_id is required$"):
                self.client.get_reporting_webhook(webhook_id)
            with self.assertRaisesRegex(CustomerIOException, "^webhook_id is required$"):
                self.client.update_reporting_webhook(webhook_id, {"disabled": True})
            with self.assertRaisesRegex(CustomerIOException, "^webhook_id is required$"):
                self.client.delete_reporting_webhook(webhook_id)
        self.assertEqual(requests_seen, [])

    def test_reporting_webhook_id_is_escaped(self):
        seen = self._expect_get("/v1/reporting_webhooks/1%2F2%3F")
        self.client.get_reporting_webhook("1/2?")
        self.assertEqual(len(seen), 1)

    def test_list_campaigns(self):
        seen = self._expect_get("/v1/campaigns")
        self.assertEqual(self.client.list_campaigns(), {})
        self.assertEqual(len(seen), 1)

    def test_get_campaign(self):
        seen = self._expect_get("/v1/campaigns/5")
        self.assertEqual(self.client.get_campaign(5), {})

        self._expect_get("/v1/campaigns/5")
        self.client.get_campaign("5")
        self.assertEqual(len(seen), 1)

    def test_get_campaign_actions(self):
        seen = self._expect_get("/v1/campaigns/5/actions")
        self.assertEqual(self.client.get_campaign_actions(5), {})

        self._expect_get("/v1/campaigns/5/actions?start=abc%3D&limit=5&sort=desc")
        self.client.get_campaign_actions(5, start="abc=", limit=5, sort="desc")

        self._expect_get("/v1/campaigns/5/actions?start=abc%3D")
        self.client.get_campaign_actions(5, start="abc=")
        self.assertEqual(len(seen), 1)

    def test_get_campaign_action(self):
        seen = self._expect_get("/v1/campaigns/5/actions/21")
        self.assertEqual(self.client.get_campaign_action(5, 21), {})
        self.assertEqual(len(seen), 1)

    def test_get_campaign_action_language(self):
        seen = self._expect_get("/v1/campaigns/5/actions/21/language/pt-BR")
        self.assertEqual(self.client.get_campaign_action_language(5, 21, "pt-BR"), {})

        # An empty language selects the default language.
        self._expect_get("/v1/campaigns/5/actions/21/language/")
        self.client.get_campaign_action_language(5, 21, "")

        self._expect_get("/v1/campaigns/5/actions/21/language/a%2Fb")
        self.client.get_campaign_action_language(5, 21, "a/b")
        self.assertEqual(len(seen), 1)

    def test_get_campaign_action_metrics(self):
        seen = self._expect_get("/v1/campaigns/5/actions/21/metrics")
        self.assertEqual(self.client.get_campaign_action_metrics(5, 21), {})

        self._expect_get(
            "/v1/campaigns/5/actions/21/metrics?version=2&start=1735718400&end=1735804800"
            "&res=days&tz=America%2FNew_York"
        )
        self.client.get_campaign_action_metrics(
            5,
            21,
            version="2",
            start=1735718400,
            end=1735804800,
            res="days",
            tz="America/New_York",
        )
        self.assertEqual(len(seen), 1)

    def test_get_campaign_action_metrics_links(self):
        seen = self._expect_get("/v1/campaigns/5/actions/21/metrics/links?period=days&steps=2")
        self.client.get_campaign_action_metrics_links(5, 21, period="days", steps=2)

        self._expect_get("/v1/campaigns/5/actions/21/metrics/links?unique=false")
        self.client.get_campaign_action_metrics_links(5, 21, unique=False)
        self.assertEqual(len(seen), 1)

    def test_get_campaign_metrics(self):
        seen = self._expect_get("/v1/campaigns/5/metrics")
        self.assertEqual(self.client.get_campaign_metrics(5), {})

        self._expect_get(
            "/v1/campaigns/5/metrics?version=2&start=1735718400&end=1735804800"
            "&res=weeks&tz=UTC&type=email"
        )
        self.client.get_campaign_metrics(
            5,
            version="2",
            start=1735718400,
            end=1735804800,
            res="weeks",
            tz="UTC",
            type="email",
        )
        self.assertEqual(len(seen), 1)

    def test_get_campaign_metrics_links(self):
        seen = self._expect_get("/v1/campaigns/5/metrics/links?period=weeks&steps=4&unique=true")
        self.client.get_campaign_metrics_links(5, period="weeks", steps=4, unique=True)
        self.assertEqual(len(seen), 1)

    def test_get_campaign_journey_metrics(self):
        seen = self._expect_get(
            "/v1/campaigns/5/journey_metrics?start=1735718400&end=1735804800&resolution=days"
        )
        self.assertEqual(
            self.client.get_campaign_journey_metrics(5, 1735718400, 1735804800, "days"), {}
        )

        self._expect_get(
            "/v1/campaigns/5/journey_metrics?start=1735718400&end=1735804800&resolution=months"
        )
        self.client.get_campaign_journey_metrics(
            5, start=1735718400, end=1735804800, resolution="months"
        )
        self.assertEqual(len(seen), 1)

    def test_get_campaign_journey_metrics_requires_window(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^start is required$"):
                self.client.get_campaign_journey_metrics(5, missing, 1735804800, "days")
            with self.assertRaisesRegex(CustomerIOException, "^end is required$"):
                self.client.get_campaign_journey_metrics(5, 1735718400, missing, "days")
            with self.assertRaisesRegex(CustomerIOException, "^resolution is required$"):
                self.client.get_campaign_journey_metrics(5, 1735718400, 1735804800, missing)
        with self.assertRaises(TypeError):
            self.client.get_campaign_journey_metrics(5)
        self.assertEqual(requests_seen, [])

    def test_get_campaign_messages(self):
        seen = self._expect_get("/v1/campaigns/5/messages")
        self.assertEqual(self.client.get_campaign_messages(5), {})

        self._expect_get(
            "/v1/campaigns/5/messages?start=abc%3D&limit=10&type=email&metric=opened"
            "&drafts=true&start_ts=1700000000&end_ts=1700086400&get_tracked_responses=false"
        )
        self.client.get_campaign_messages(
            5,
            start="abc=",
            limit=10,
            type="email",
            metric="opened",
            drafts=True,
            start_ts=1700000000,
            end_ts=1700086400,
            get_tracked_responses=False,
        )

        self._expect_get("/v1/campaigns/5/messages?drafts=false")
        self.client.get_campaign_messages(5, drafts=False)
        self.assertEqual(len(seen), 1)

    def test_campaign_methods_take_options_by_keyword_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        calls = (
            lambda: self.client.get_campaign_actions(5, "abc="),
            lambda: self.client.get_campaign_action_metrics(5, 21, "2"),
            lambda: self.client.get_campaign_action_metrics_links(5, 21, "days"),
            lambda: self.client.get_campaign_metrics(5, "2"),
            lambda: self.client.get_campaign_metrics_links(5, "days"),
            lambda: self.client.get_campaign_messages(5, "abc="),
        )
        for call in calls:
            with self.assertRaises(TypeError):
                call()
        self.assertEqual(requests_seen, [])

    def test_campaign_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            for method in (
                self.client.get_campaign,
                self.client.get_campaign_actions,
                self.client.get_campaign_metrics,
                self.client.get_campaign_metrics_links,
                self.client.get_campaign_messages,
            ):
                with self.assertRaisesRegex(CustomerIOException, "^campaign_id is required$"):
                    method(missing)
            with self.assertRaisesRegex(CustomerIOException, "^campaign_id is required$"):
                self.client.get_campaign_journey_metrics(missing, 1735718400, 1735804800, "days")
            with self.assertRaisesRegex(CustomerIOException, "^campaign_id is required$"):
                self.client.get_campaign_action(missing, 21)
            for method in (
                self.client.get_campaign_action,
                self.client.get_campaign_action_metrics,
                self.client.get_campaign_action_metrics_links,
            ):
                with self.assertRaisesRegex(CustomerIOException, "^action_id is required$"):
                    method(5, missing)
            with self.assertRaisesRegex(CustomerIOException, "^action_id is required$"):
                self.client.get_campaign_action_language(5, missing, "fr")
        with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
            self.client.get_campaign_action_language(5, 21, None)
        self.assertEqual(requests_seen, [])

    def test_campaign_ids_are_escaped(self):
        seen = self._expect_get("/v1/campaigns/1%2F2%3F/actions/3%2F4")
        self.client.get_campaign_action("1/2?", "3/4")
        self.assertEqual(len(seen), 1)

    def _expect_put(self, url_suffix, body):
        """Checks the next requests are PUTs to ``url_suffix`` with ``body``."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": url_suffix,
                    "body": body,
                },
            )

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_update_campaign_action(self):
        content = {"subject": "Welcome", "body": "<p>Hello</p>", "sending_state": "draft"}
        seen = self._expect_put("/v1/campaigns/5/actions/21", content)
        self.assertEqual(self.client.update_campaign_action(5, 21, content), {})
        self.client.update_campaign_action("5", "21", content)

        webhook = {"url": "https://example.com/hook", "method": "POST", "headers": []}
        seen_webhook = self._expect_put("/v1/campaigns/5/actions/21", webhook)
        self.client.update_campaign_action(5, 21, webhook)
        self.assertEqual((len(seen), len(seen_webhook)), (2, 1))

    def test_update_campaign_action_language(self):
        content = {"subject": "Bienvenue"}
        seen = self._expect_put("/v1/campaigns/5/actions/21/language/pt-BR", content)
        self.assertEqual(self.client.update_campaign_action_language(5, 21, "pt-BR", content), {})

        # An empty language updates the default language.
        seen_default = self._expect_put("/v1/campaigns/5/actions/21/language/", content)
        self.client.update_campaign_action_language(5, 21, "", content)

        seen_escaped = self._expect_put("/v1/campaigns/5/actions/21/language/a%2Fb%3F", content)
        self.client.update_campaign_action_language(5, 21, "a/b?", content)
        self.assertEqual((len(seen), len(seen_default), len(seen_escaped)), (1, 1, 1))

    def test_update_campaign_action_ids_are_escaped(self):
        content = {"body": "x"}
        seen = self._expect_put("/v1/campaigns/1%2F2%3F/actions/3%2F4", content)
        self.client.update_campaign_action("1/2?", "3/4", content)

        seen_language = self._expect_put(
            "/v1/campaigns/1%2F2%3F/actions/3%2F4/language/fr", content
        )
        self.client.update_campaign_action_language("1/2?", "3/4", "fr", content)
        self.assertEqual((len(seen), len(seen_language)), (1, 1))

    def test_update_campaign_action_requires_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        content = {"body": "x"}
        for missing in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^campaign_id is required$"):
                self.client.update_campaign_action(missing, 21, content)
            with self.assertRaisesRegex(CustomerIOException, "^action_id is required$"):
                self.client.update_campaign_action(5, missing, content)
            with self.assertRaisesRegex(CustomerIOException, "^campaign_id is required$"):
                self.client.update_campaign_action_language(missing, 21, "fr", content)
            with self.assertRaisesRegex(CustomerIOException, "^action_id is required$"):
                self.client.update_campaign_action_language(5, missing, "fr", content)
        with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
            self.client.update_campaign_action_language(5, 21, None, content)
        for not_a_dict in (None, "body", [("body", "x")]):
            with self.assertRaisesRegex(CustomerIOException, "^content must be a dict$"):
                self.client.update_campaign_action(5, 21, not_a_dict)
            with self.assertRaisesRegex(CustomerIOException, "^content must be a dict$"):
                self.client.update_campaign_action_language(5, 21, "fr", not_a_dict)
        self.assertEqual(requests_seen, [])

    def _expect_trigger(self, body):
        """Checks the next requests are trigger POSTs to broadcast 7 with ``body``."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/campaigns/7/triggers",
                    "body": body,
                },
            )

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_trigger_broadcast_default_audience(self):
        seen = self._expect_trigger({})
        self.assertEqual(self.client.trigger_broadcast(7), {})
        self.client.trigger_broadcast("7", TriggerBroadcastRequest())
        self.client.trigger_broadcast(7, {})

        seen_data = self._expect_trigger({"data": {"headline": "Sale"}, "scheduled_at": 1796128200})
        self.client.trigger_broadcast(
            7, TriggerBroadcastRequest(data={"headline": "Sale"}, scheduled_at=1796128200)
        )
        self.assertEqual((len(seen), len(seen_data)), (3, 1))

    def test_trigger_broadcast_audiences(self):
        segment = {"segment": {"id": 3}}
        device = {"device_attribute": {"field": "id", "operator": "exists"}}
        cases = [
            (
                TriggerBroadcastRequest(recipients=segment, filter=device),
                {"recipients": segment, "filter": device},
            ),
            (
                TriggerBroadcastRequest(ids=["1", "2"], id_ignore_missing=True),
                {"ids": ["1", "2"], "id_ignore_missing": True},
            ),
            (
                TriggerBroadcastRequest(
                    emails=["a@example.com"], email_ignore_missing=True, email_add_duplicates=False
                ),
                {
                    "emails": ["a@example.com"],
                    "email_ignore_missing": True,
                    "email_add_duplicates": False,
                },
            ),
            (
                TriggerBroadcastRequest(
                    phones=["+12065550101"], phone_ignore_missing=True, phone_add_duplicates=True
                ),
                {
                    "phones": ["+12065550101"],
                    "phone_ignore_missing": True,
                    "phone_add_duplicates": True,
                },
            ),
            (
                TriggerBroadcastRequest(
                    per_user_data=[{"phone": "+12065550101", "data": {"code": "A1"}}],
                    phone_ignore_missing=True,
                ),
                {
                    "per_user_data": [{"phone": "+12065550101", "data": {"code": "A1"}}],
                    "phone_ignore_missing": True,
                },
            ),
            (
                TriggerBroadcastRequest(
                    data_file_url="https://example.com/people.jsonl", phone_add_duplicates=True
                ),
                {"data_file_url": "https://example.com/people.jsonl", "phone_add_duplicates": True},
            ),
        ]
        for request, body in cases:
            seen = self._expect_trigger(body)
            self.client.trigger_broadcast(7, request)
            # The same keys as a dict are sent as given.
            self.client.trigger_broadcast(7, dict(body))
            self.assertEqual(len(seen), 2)

    def test_trigger_broadcast_options(self):
        body = {
            "ids": ["1"],
            "data": {"headline": "Sale"},
            "scheduled_at": 1796128200,
            "expires_after": 3600,
            "rate_limit": {"rate": 1000, "period": "hour", "spread": False},
            "filter": {"segment": {"id": 4}},
        }
        seen = self._expect_trigger(body)
        self.client.trigger_broadcast(7, TriggerBroadcastRequest(**body))

        # A datetime is sent as a Unix timestamp, like elsewhere in the client.
        seen_dt = self._expect_trigger({"ids": ["1"], "scheduled_at": 1796128200})
        scheduled = datetime.fromtimestamp(1796128200, tz=timezone.utc)
        self.client.trigger_broadcast(7, TriggerBroadcastRequest(ids=["1"], scheduled_at=scheduled))
        self.assertEqual((len(seen), len(seen_dt)), (1, 1))

    def test_trigger_broadcast_request_takes_keywords_only(self):
        with self.assertRaises(TypeError):
            TriggerBroadcastRequest({"segment": {"id": 3}})

    def test_trigger_broadcast_allows_one_audience(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        message = (
            "^only one of recipients, ids, emails, phones, per_user_data, data_file_url "
            "can be given$"
        )
        for request in (
            TriggerBroadcastRequest(ids=["1"], emails=["a@example.com"]),
            TriggerBroadcastRequest(phones=["+12065550101"], recipients={"segment": {"id": 3}}),
            TriggerBroadcastRequest(ids=[], data_file_url="https://example.com/people.jsonl"),
            {"phones": ["+12065550101"], "per_user_data": []},
        ):
            with self.assertRaisesRegex(CustomerIOException, message):
                self.client.trigger_broadcast(7, request)
        self.assertEqual(requests_seen, [])

    def test_trigger_broadcast_requires_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for broadcast_id in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^broadcast_id is required$"):
                self.client.trigger_broadcast(broadcast_id)
        for request in ("ids", ["1"], 7):
            with self.assertRaisesRegex(
                CustomerIOException, "^request must be a dict or a TriggerBroadcastRequest$"
            ):
                self.client.trigger_broadcast(7, request)
        self.assertEqual(requests_seen, [])

    def test_get_broadcast_trigger_status(self):
        seen = self._expect_get("/v1/campaigns/7/triggers/12")
        self.assertEqual(self.client.get_broadcast_trigger_status(7, 12), {})
        self._expect_get("/v1/campaigns/7/triggers/12")
        self.client.get_broadcast_trigger_status("7", "12")
        self.assertEqual(len(seen), 1)

    def test_get_broadcast_trigger_errors(self):
        seen = self._expect_get("/v1/campaigns/7/triggers/12/errors")
        self.assertEqual(self.client.get_broadcast_trigger_errors(7, 12), {})

        self._expect_get("/v1/campaigns/7/triggers/12/errors?start=40&limit=20")
        self.client.get_broadcast_trigger_errors(7, 12, start=40, limit=20)
        self.assertEqual(len(seen), 1)

        with self.assertRaises(TypeError):
            self.client.get_broadcast_trigger_errors(7, 12, 40)

    def test_cancel_broadcast_trigger(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertNotIn("Content-Type", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/campaigns/7/triggers/12/cancel"),
                f"url: {request.url} expected suffix: /v1/campaigns/7/triggers/12/cancel",
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.cancel_broadcast_trigger(7, 12), {})
        self.assertEqual(len(requests_seen), 1)

    def test_broadcast_trigger_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        methods = (
            self.client.get_broadcast_trigger_status,
            self.client.get_broadcast_trigger_errors,
            self.client.cancel_broadcast_trigger,
        )
        for missing in (None, ""):
            for method in methods:
                with self.assertRaisesRegex(CustomerIOException, "^broadcast_id is required$"):
                    method(missing, 12)
                with self.assertRaisesRegex(CustomerIOException, "^broadcast_id is required$"):
                    method(missing, missing)
                with self.assertRaisesRegex(CustomerIOException, "^trigger_id is required$"):
                    method(7, missing)
        self.assertEqual(requests_seen, [])

    def test_broadcast_trigger_ids_are_escaped(self):
        seen = self._expect_get("/v1/campaigns/1%2F2%3F/triggers/3%2F4/errors?limit=5")
        self.client.get_broadcast_trigger_errors("1/2?", "3/4", limit=5)
        self.assertEqual(len(seen), 1)

    def test_list_newsletters(self):
        seen = self._expect_get("/v1/newsletters")
        self.assertEqual(self.client.list_newsletters(), {})

        self._expect_get("/v1/newsletters?start=abc%3D&limit=5&sort=desc")
        self.client.list_newsletters(start="abc=", limit=5, sort="desc")

        self._expect_get("/v1/newsletters?limit=100")
        self.client.list_newsletters(limit=100)
        self.assertEqual(len(seen), 1)

    def test_get_newsletter(self):
        seen = self._expect_get("/v1/newsletters/7")
        self.assertEqual(self.client.get_newsletter(7), {})

        self._expect_get("/v1/newsletters/7")
        self.client.get_newsletter("7")
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_contents(self):
        seen = self._expect_get("/v1/newsletters/7/contents")
        self.assertEqual(self.client.get_newsletter_contents(7), {})
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_content(self):
        seen = self._expect_get("/v1/newsletters/7/contents/31")
        self.assertEqual(self.client.get_newsletter_content(7, 31), {})
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_language(self):
        seen = self._expect_get("/v1/newsletters/7/language/pt-BR")
        self.assertEqual(self.client.get_newsletter_language(7, "pt-BR"), {})

        # An empty language selects the default language.
        self._expect_get("/v1/newsletters/7/language/")
        self.client.get_newsletter_language(7, "")

        self._expect_get("/v1/newsletters/7/language/a%2Fb%3F")
        self.client.get_newsletter_language(7, "a/b?")
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_metrics(self):
        seen = self._expect_get("/v1/newsletters/7/metrics")
        self.assertEqual(self.client.get_newsletter_metrics(7), {})

        self._expect_get("/v1/newsletters/7/metrics?period=days&steps=7")
        self.client.get_newsletter_metrics(7, period="days", steps=7)

        self._expect_get("/v1/newsletters/7/metrics?steps=3")
        self.client.get_newsletter_metrics(7, steps=3)
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_metrics_links(self):
        seen = self._expect_get("/v1/newsletters/7/metrics/links")
        self.assertEqual(self.client.get_newsletter_metrics_links(7), {})

        self._expect_get("/v1/newsletters/7/metrics/links?period=weeks&steps=4&unique=true")
        self.client.get_newsletter_metrics_links(7, period="weeks", steps=4, unique=True)

        self._expect_get("/v1/newsletters/7/metrics/links?unique=false")
        self.client.get_newsletter_metrics_links(7, unique=False)
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_content_metrics(self):
        seen = self._expect_get("/v1/newsletters/7/contents/31/metrics")
        self.assertEqual(self.client.get_newsletter_content_metrics(7, 31), {})

        self._expect_get("/v1/newsletters/7/contents/31/metrics?period=hours&steps=24")
        self.client.get_newsletter_content_metrics(7, 31, period="hours", steps=24)
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_content_metrics_links(self):
        seen = self._expect_get("/v1/newsletters/7/contents/31/metrics/links")
        self.assertEqual(self.client.get_newsletter_content_metrics_links(7, 31), {})

        self._expect_get("/v1/newsletters/7/contents/31/metrics/links?period=months&steps=2")
        self.client.get_newsletter_content_metrics_links(7, 31, period="months", steps=2)

        self._expect_get(
            "/v1/newsletters/7/contents/31/metrics/links?period=months&steps=12&unique=true"
        )
        self.client.get_newsletter_content_metrics_links(
            7, 31, period="months", steps=12, unique=True
        )

        self._expect_get("/v1/newsletters/7/contents/31/metrics/links?unique=false")
        self.client.get_newsletter_content_metrics_links(7, 31, unique=False)
        self.assertEqual(len(seen), 1)

    def test_get_newsletter_messages(self):
        seen = self._expect_get("/v1/newsletters/7/messages")
        self.assertEqual(self.client.get_newsletter_messages(7), {})

        self._expect_get(
            "/v1/newsletters/7/messages?start=abc%3D&limit=10&metric=opened"
            "&start_ts=1700000000&end_ts=1700086400&get_tracked_responses=false"
        )
        self.client.get_newsletter_messages(
            7,
            start="abc=",
            limit=10,
            metric="opened",
            start_ts=1700000000,
            end_ts=1700086400,
            get_tracked_responses=False,
        )

        self._expect_get("/v1/newsletters/7/messages?get_tracked_responses=true")
        self.client.get_newsletter_messages(7, get_tracked_responses=True)
        self.assertEqual(len(seen), 1)

    def test_newsletter_methods_take_options_by_keyword_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        calls = (
            lambda: self.client.list_newsletters("abc="),
            lambda: self.client.get_newsletter_metrics(7, "days"),
            lambda: self.client.get_newsletter_metrics_links(7, "days"),
            lambda: self.client.get_newsletter_content_metrics(7, 31, "days"),
            lambda: self.client.get_newsletter_content_metrics_links(7, 31, "days"),
            lambda: self.client.get_newsletter_messages(7, "abc="),
        )
        for call in calls:
            with self.assertRaises(TypeError):
                call()
        self.assertEqual(requests_seen, [])

    def test_newsletter_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            for method in (
                self.client.get_newsletter,
                self.client.get_newsletter_contents,
                self.client.get_newsletter_metrics,
                self.client.get_newsletter_metrics_links,
                self.client.get_newsletter_messages,
            ):
                with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                    method(missing)
            for method in (
                self.client.get_newsletter_content,
                self.client.get_newsletter_content_metrics,
                self.client.get_newsletter_content_metrics_links,
            ):
                with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                    method(missing, 31)
                with self.assertRaisesRegex(CustomerIOException, "^content_id is required$"):
                    method(7, missing)
            with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                self.client.get_newsletter_language(missing, "fr")
        with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
            self.client.get_newsletter_language(7, None)
        self.assertEqual(requests_seen, [])

    def test_newsletter_ids_are_escaped(self):
        seen = self._expect_get("/v1/newsletters/1%2F2%3F/contents/3%2F4/metrics/links")
        self.client.get_newsletter_content_metrics_links("1/2?", "3/4")
        self.assertEqual(len(seen), 1)

    def _expect_post(self, url_suffix, body):
        """Checks the next requests are POSTs to ``url_suffix`` with ``body``."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": url_suffix,
                    "body": body,
                },
            )

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def _expect_delete(self, url_suffix):
        """Checks the next requests are body-less DELETEs to ``url_suffix`` answered 204."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "DELETE")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith(url_suffix),
                f"url: {request.url} expected suffix: {url_suffix}",
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_get_newsletter_test_groups(self):
        seen = self._expect_get("/v1/newsletters/7/test_groups")
        self.assertEqual(self.client.get_newsletter_test_groups(7), {})
        self.client.get_newsletter_test_groups("7")
        self.assertEqual(len(seen), 2)

    def test_get_newsletter_test_group_language(self):
        seen = self._expect_get("/v1/newsletters/7/test_group/2/language/pt-BR")
        self.assertEqual(self.client.get_newsletter_test_group_language(7, 2, "pt-BR"), {})

        # An empty language selects the group's default language; test group 0 is valid.
        seen_default = self._expect_get("/v1/newsletters/7/test_group/0/language/")
        self.client.get_newsletter_test_group_language(7, 0, "")

        seen_escaped = self._expect_get("/v1/newsletters/7/test_group/2/language/a%2Fb%3F")
        self.client.get_newsletter_test_group_language(7, 2, "a/b?")
        self.assertEqual((len(seen), len(seen_default), len(seen_escaped)), (1, 1, 1))

    def test_update_newsletter_content(self):
        content = {"subject": "This week", "body": "<p>Hello</p>", "from_id": 3}
        seen = self._expect_put("/v1/newsletters/7/contents/31", content)
        self.assertEqual(self.client.update_newsletter_content(7, 31, content), {})
        self.client.update_newsletter_content("7", "31", content)

        seen_one = self._expect_put("/v1/newsletters/7/contents/31", {"subject": "Hi"})
        self.client.update_newsletter_content(7, 31, {"subject": "Hi"})
        self.assertEqual((len(seen), len(seen_one)), (2, 1))

    def test_create_newsletter_language(self):
        content = {"language": "fr", "subject": "Bonjour", "body": "<p>Salut</p>"}
        seen = self._expect_post("/v1/newsletters/7/language", content)
        self.assertEqual(self.client.create_newsletter_language(7, content), {})
        self.assertEqual(len(seen), 1)

    def test_update_newsletter_language(self):
        content = {"subject": "Bonjour"}
        seen = self._expect_put("/v1/newsletters/7/language/pt-BR", content)
        self.assertEqual(self.client.update_newsletter_language(7, "pt-BR", content), {})

        # An empty language updates the default language.
        seen_default = self._expect_put("/v1/newsletters/7/language/", content)
        self.client.update_newsletter_language(7, "", content)

        seen_escaped = self._expect_put("/v1/newsletters/7/language/a%2Fb%3F", content)
        self.client.update_newsletter_language(7, "a/b?", content)
        self.assertEqual((len(seen), len(seen_default), len(seen_escaped)), (1, 1, 1))

    def test_delete_newsletter_language(self):
        seen = self._expect_delete("/v1/newsletters/7/language/pt-BR")
        self.assertIsNone(self.client.delete_newsletter_language(7, "pt-BR"))

        seen_escaped = self._expect_delete("/v1/newsletters/7/language/a%2Fb%3F")
        self.client.delete_newsletter_language("7", "a/b?")
        self.assertEqual((len(seen), len(seen_escaped)), (1, 1))

    def test_create_newsletter_test_group(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertNotIn("Content-Type", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/newsletters/7/test_groups"),
                f"url: {request.url} expected suffix: /v1/newsletters/7/test_groups",
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.create_newsletter_test_group(7), {})
        self.assertEqual(len(requests_seen), 1)

    def test_create_newsletter_test_group_language(self):
        content = {"language": "fr", "subject": "Bonjour", "body": "<p>Salut</p>"}
        seen = self._expect_post("/v1/newsletters/7/test_group/2/language", content)
        self.assertEqual(self.client.create_newsletter_test_group_language(7, 2, content), {})

        seen_zero = self._expect_post("/v1/newsletters/7/test_group/0/language", content)
        self.client.create_newsletter_test_group_language("7", 0, content)
        self.assertEqual((len(seen), len(seen_zero)), (1, 1))

    def test_update_newsletter_test_group_language(self):
        content = {"subject": "Bonjour"}
        seen = self._expect_put("/v1/newsletters/7/test_group/2/language/pt-BR", content)
        result = self.client.update_newsletter_test_group_language(7, 2, "pt-BR", content)
        self.assertEqual(result, {})

        # An empty language updates the group's default language.
        seen_default = self._expect_put("/v1/newsletters/7/test_group/2/language/", content)
        self.client.update_newsletter_test_group_language(7, 2, "", content)

        seen_escaped = self._expect_put("/v1/newsletters/7/test_group/2/language/a%2Fb%3F", content)
        self.client.update_newsletter_test_group_language(7, 2, "a/b?", content)
        self.assertEqual((len(seen), len(seen_default), len(seen_escaped)), (1, 1, 1))

    def test_delete_newsletter_test_group_language(self):
        seen = self._expect_delete("/v1/newsletters/7/test_group/2/language/pt-BR")
        self.assertIsNone(self.client.delete_newsletter_test_group_language(7, 2, "pt-BR"))

        seen_zero = self._expect_delete("/v1/newsletters/7/test_group/0/language/a%2Fb%3F")
        self.client.delete_newsletter_test_group_language("7", 0, "a/b?")
        self.assertEqual((len(seen), len(seen_zero)), (1, 1))

    def test_newsletter_variant_ids_are_escaped(self):
        content = {"body": "x"}
        seen = self._expect_put("/v1/newsletters/1%2F2%3F/contents/3%2F4", content)
        self.client.update_newsletter_content("1/2?", "3/4", content)

        seen_group = self._expect_put(
            "/v1/newsletters/1%2F2%3F/test_group/3%2F4/language/fr", content
        )
        self.client.update_newsletter_test_group_language("1/2?", "3/4", "fr", content)

        seen_delete = self._expect_delete("/v1/newsletters/1%2F2%3F/test_group/3%2F4/language/fr")
        self.client.delete_newsletter_test_group_language("1/2?", "3/4", "fr")
        self.assertEqual((len(seen), len(seen_group), len(seen_delete)), (1, 1, 1))

    def test_newsletter_variant_methods_require_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        content = {"language": "fr", "subject": "Bonjour", "body": "x"}
        for missing in (None, ""):
            for method, args in (
                (c.get_newsletter_test_groups, (missing,)),
                (c.get_newsletter_test_group_language, (missing, 2, "fr")),
                (c.update_newsletter_content, (missing, 31, content)),
                (c.create_newsletter_language, (missing, content)),
                (c.update_newsletter_language, (missing, "fr", content)),
                (c.delete_newsletter_language, (missing, "fr")),
                (c.create_newsletter_test_group, (missing,)),
                (c.create_newsletter_test_group_language, (missing, 2, content)),
                (c.update_newsletter_test_group_language, (missing, 2, "fr", content)),
                (c.delete_newsletter_test_group_language, (missing, 2, "fr")),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                    method(*args)
            with self.assertRaisesRegex(CustomerIOException, "^content_id is required$"):
                c.update_newsletter_content(7, missing, content)
            for method, args in (
                (c.get_newsletter_test_group_language, (7, missing, "fr")),
                (c.create_newsletter_test_group_language, (7, missing, content)),
                (c.update_newsletter_test_group_language, (7, missing, "fr", content)),
                (c.delete_newsletter_test_group_language, (7, missing, "fr")),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^test_group_id is required$"):
                    method(*args)
            # The default language can't be deleted, so the deletes refuse an empty one.
            with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
                c.delete_newsletter_language(7, missing)
            with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
                c.delete_newsletter_test_group_language(7, 2, missing)
        for method, args in (
            (c.get_newsletter_test_group_language, (7, 2, None)),
            (c.update_newsletter_language, (7, None, content)),
            (c.update_newsletter_test_group_language, (7, 2, None, content)),
        ):
            with self.assertRaisesRegex(CustomerIOException, "^language is required$"):
                method(*args)
        for not_a_dict in (None, "body", [("body", "x")]):
            for method, args in (
                (c.update_newsletter_content, (7, 31, not_a_dict)),
                (c.create_newsletter_language, (7, not_a_dict)),
                (c.update_newsletter_language, (7, "fr", not_a_dict)),
                (c.create_newsletter_test_group_language, (7, 2, not_a_dict)),
                (c.update_newsletter_test_group_language, (7, 2, "fr", not_a_dict)),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^content must be a dict$"):
                    method(*args)
        self.assertEqual(requests_seen, [])

    def test_create_newsletter(self):
        newsletter = {
            "name": "Weekly update",
            "type": "email",
            "recipients": {"and": [{"or": [{"segment": {"id": 7}}]}]},
            "subject": "This week",
            "body": "<p>Hi</p>",
        }
        seen = self._expect_post("/v1/newsletters", newsletter)
        self.assertEqual(self.client.create_newsletter(newsletter), {})

        # Every field is sent as given.
        full = dict(
            newsletter,
            send_now=True,
            subscription_topic_id=2,
            tag_ids=[1, 2],
            deduped=False,
            rate_limit_email_rate=500,
            rate_limit_time_period=60,
            rate_limit_spread=True,
        )
        seen_full = self._expect_post("/v1/newsletters", full)
        self.client.create_newsletter(full)
        self.assertEqual((len(seen), len(seen_full)), (1, 1))

    def test_create_newsletter_trigger_mode(self):
        # trigger_mode is sent as given, like every other field.
        for trigger_mode in ("api", "none"):
            newsletter = {
                "name": "Order shipped",
                "type": "email",
                "trigger_mode": trigger_mode,
                "recipients": {"and": [{"or": [{"segment": {"id": 7}}]}]},
                "subject": "Your order shipped",
                "body": "<p>On its way</p>",
                "from_id": 3,
            }
            seen = self._expect_post("/v1/newsletters", newsletter)
            self.assertEqual(self.client.create_newsletter(newsletter), {})
            self.assertEqual(len(seen), 1)
            self.assertEqual(json.loads(seen[0].body)["trigger_mode"], trigger_mode)

    def test_activate_newsletter(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertNotIn("Content-Type", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/newsletters/7/activate"),
                f"url: {request.url} expected suffix: /v1/newsletters/7/activate",
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.activate_newsletter(7), {})
        self.client.activate_newsletter("7")
        self.assertEqual(len(requests_seen), 2)

    def test_activate_newsletter_requires_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                self.client.activate_newsletter(missing)
        self.assertEqual(requests_seen, [])

    def test_activate_newsletter_id_is_escaped(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            suffix = "/v1/newsletters/1%2F2%3F/activate"
            self.assertTrue(resp.request.url.endswith(suffix), resp.request.url)

        self.client.http.hooks = dict(response=check_request)
        self.client.activate_newsletter("1/2?")
        self.assertEqual(len(requests_seen), 1)

    def test_delete_newsletter(self):
        seen = self._expect_delete("/v1/newsletters/7")
        self.assertIsNone(self.client.delete_newsletter(7))
        self.assertIsNone(self.client.delete_newsletter("7"))

        seen_escaped = self._expect_delete("/v1/newsletters/1%2F2%3F")
        self.client.delete_newsletter("1/2?")
        self.assertEqual((len(seen), len(seen_escaped)), (2, 1))

    def test_send_newsletter(self):
        # Without options the body is an empty object.
        seen = self._expect_post("/v1/newsletters/7/send", {})
        self.assertEqual(self.client.send_newsletter(7), {})
        self.client.send_newsletter("7", {})
        self.assertEqual([request.body for request in seen], [b"{}", b"{}"])

        options = {
            "rate_limit_email_rate": 1000,
            "rate_limit_time_period": 3600,
            "rate_limit_spread": True,
            "expires_after": 21600,
        }
        seen_options = self._expect_post("/v1/newsletters/7/send", options)
        self.client.send_newsletter(7, options)
        self.assertEqual(len(seen_options), 1)

    def test_schedule_newsletter(self):
        options = {"scheduled_at": 1719849600, "timezone": "America/New_York"}
        seen = self._expect_post("/v1/newsletters/7/schedule", options)
        self.assertEqual(self.client.schedule_newsletter(7, options), {})
        self.client.schedule_newsletter("7", options)

        full = dict(
            options,
            tz_match_enabled=False,
            expires_after=3600,
            rate_limit_email_rate=500,
            rate_limit_time_period=60,
        )
        seen_full = self._expect_post("/v1/newsletters/7/schedule", full)
        self.client.schedule_newsletter(7, full)

        # scheduled_at 0 deschedules and needs no timezone.
        seen_deschedule = self._expect_post("/v1/newsletters/7/schedule", {"scheduled_at": 0})
        self.client.schedule_newsletter(7, {"scheduled_at": 0})
        self.assertEqual(seen_deschedule[0].body, b'{"scheduled_at": 0}')
        self.assertEqual((len(seen), len(seen_full), len(seen_deschedule)), (2, 1, 1))

    def test_newsletter_send_methods_require_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        schedule = {"scheduled_at": 1719849600, "timezone": "America/New_York"}
        for missing in (None, ""):
            for method, args in (
                (c.delete_newsletter, (missing,)),
                (c.send_newsletter, (missing,)),
                (c.schedule_newsletter, (missing, schedule)),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                    method(*args)
        for not_a_dict in (None, "Weekly update", [("name", "Weekly update")]):
            with self.assertRaisesRegex(CustomerIOException, "^newsletter must be a dict$"):
                c.create_newsletter(not_a_dict)
        for name in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
                c.create_newsletter({"name": name, "type": "email"})
        with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
            c.create_newsletter({"type": "email", "subject": "This week"})
        for not_a_dict in ("now", [("expires_after", 60)]):
            with self.assertRaisesRegex(CustomerIOException, "^options must be a dict$"):
                c.send_newsletter(7, not_a_dict)
        for not_a_dict in (None, "tomorrow", [("scheduled_at", 0)]):
            with self.assertRaisesRegex(CustomerIOException, "^options must be a dict$"):
                c.schedule_newsletter(7, not_a_dict)
        for options in ({}, {"timezone": "America/New_York"}, {"scheduled_at": None}):
            with self.assertRaisesRegex(CustomerIOException, "^scheduled_at is required$"):
                c.schedule_newsletter(7, options)
        for scheduled_at in ("1719849600", 1719849600.0, True, False):
            with self.assertRaisesRegex(CustomerIOException, "^scheduled_at must be an integer$"):
                c.schedule_newsletter(7, {"scheduled_at": scheduled_at, "timezone": "UTC"})
        for timezone_value in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^timezone is required$"):
                c.schedule_newsletter(7, {"scheduled_at": 1719849600, "timezone": timezone_value})
        with self.assertRaisesRegex(CustomerIOException, "^timezone is required$"):
            c.schedule_newsletter(7, {"scheduled_at": 1719849600})
        self.assertEqual(requests_seen, [])

    def test_trigger_newsletter_default_audience(self):
        # Without a request the body is an empty object.
        seen = self._expect_post("/v1/newsletters/7/triggers", {})
        self.assertEqual(self.client.trigger_newsletter(7), {})
        self.client.trigger_newsletter("7", TriggerNewsletterRequest())
        self.client.trigger_newsletter(7, {})
        self.assertEqual([request.body for request in seen], [b"{}"] * 3)

        body = {"data": {"headline": "Sale"}, "scheduled_at": 1796128200}
        seen_data = self._expect_post("/v1/newsletters/7/triggers", body)
        self.client.trigger_newsletter(7, TriggerNewsletterRequest(**body))
        self.assertEqual(len(seen_data), 1)

    def test_trigger_newsletter_audiences(self):
        segment = {"segment": {"id": 3}}
        device = {"device_attribute": {"field": "id", "operator": "exists"}}
        cases = [
            {"recipients": segment, "filter": device},
            {"ids": ["1", "2"], "id_ignore_missing": True, "filter": device},
            {
                "emails": ["a@example.com"],
                "email_ignore_missing": True,
                "email_add_duplicates": False,
            },
            {
                "phones": ["+12065550101"],
                "phone_ignore_missing": True,
                "phone_add_duplicates": True,
            },
            {
                "per_user_data": [{"phone": "+12065550101", "data": {"code": "A1"}}],
                "phone_ignore_missing": True,
            },
            {"data_file_url": "https://example.com/people.jsonl", "email_add_duplicates": True},
        ]
        for body in cases:
            seen = self._expect_post("/v1/newsletters/7/triggers", body)
            self.client.trigger_newsletter(7, TriggerNewsletterRequest(**body))
            # The same keys as a dict are sent as given.
            self.client.trigger_newsletter(7, dict(body))
            self.assertEqual(len(seen), 2)

    def test_trigger_newsletter_options(self):
        body = {
            "ids": ["1"],
            "data": {"headline": "Sale"},
            "scheduled_at": 1796128200,
            "expires_after": 3600,
            "rate_limit": {"rate": 1000, "period": "hour", "spread": False},
            "filter": {"segment": {"id": 4}},
        }
        seen = self._expect_post("/v1/newsletters/7/triggers", body)
        self.client.trigger_newsletter(7, TriggerNewsletterRequest(**body))

        # A datetime is sent as a Unix timestamp, like elsewhere in the client.
        seen_dt = self._expect_post(
            "/v1/newsletters/7/triggers", {"ids": ["1"], "scheduled_at": 1796128200}
        )
        scheduled = datetime.fromtimestamp(1796128200, tz=timezone.utc)
        self.client.trigger_newsletter(
            7, TriggerNewsletterRequest(ids=["1"], scheduled_at=scheduled)
        )
        self.assertEqual((len(seen), len(seen_dt)), (1, 1))

    def test_trigger_newsletter_request_fields(self):
        with self.assertRaises(TypeError):
            TriggerNewsletterRequest({"segment": {"id": 3}})
        # Only the keys the trigger endpoint documents can be set.
        for key in ("send_to_everyone", "acknowledge_recent_trigger", "name"):
            with self.assertRaises(TypeError):
                TriggerNewsletterRequest(**{key: True})

    def test_trigger_newsletter_allows_one_audience(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        message = (
            "^only one of recipients, ids, emails, phones, per_user_data, data_file_url "
            "can be given$"
        )
        for request in (
            TriggerNewsletterRequest(ids=["1"], emails=["a@example.com"]),
            TriggerNewsletterRequest(phones=["+12065550101"], recipients={"segment": {"id": 3}}),
            TriggerNewsletterRequest(ids=[], data_file_url="https://example.com/people.jsonl"),
            {"phones": ["+12065550101"], "per_user_data": []},
        ):
            with self.assertRaisesRegex(CustomerIOException, message):
                self.client.trigger_newsletter(7, request)
        self.assertEqual(requests_seen, [])

    def test_trigger_newsletter_requires_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for newsletter_id in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                self.client.trigger_newsletter(newsletter_id)
        for request in ("ids", ["1"], 7, TriggerBroadcastRequest(ids=["1"])):
            with self.assertRaisesRegex(
                CustomerIOException, "^request must be a dict or a TriggerNewsletterRequest$"
            ):
                self.client.trigger_newsletter(7, request)
        self.assertEqual(requests_seen, [])

    def test_cancel_newsletter_trigger(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertNotIn("Content-Type", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith("/v1/newsletters/7/triggers/12/cancel"),
                f"url: {request.url} expected suffix: /v1/newsletters/7/triggers/12/cancel",
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.cancel_newsletter_trigger(7, 12), {})
        self.client.cancel_newsletter_trigger("7", "12")
        self.assertEqual(len(requests_seen), 2)

    def test_cancel_newsletter_trigger_requires_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                self.client.cancel_newsletter_trigger(missing, 12)
            with self.assertRaisesRegex(CustomerIOException, "^newsletter_id is required$"):
                self.client.cancel_newsletter_trigger(missing, missing)
            with self.assertRaisesRegex(CustomerIOException, "^trigger_id is required$"):
                self.client.cancel_newsletter_trigger(7, missing)
        self.assertEqual(requests_seen, [])

    def test_newsletter_trigger_ids_are_escaped(self):
        seen = self._expect_post("/v1/newsletters/1%2F2%3F/triggers", {"ids": ["1"]})
        self.client.trigger_newsletter("1/2?", {"ids": ["1"]})
        self.assertEqual(len(seen), 1)

        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            suffix = "/v1/newsletters/1%2F2%3F/triggers/3%2F4/cancel"
            self.assertTrue(resp.request.url.endswith(suffix), resp.request.url)

        self.client.http.hooks = dict(response=check_request)
        self.client.cancel_newsletter_trigger("1/2?", "3/4")
        self.assertEqual(len(requests_seen), 1)

    def test_list_collections(self):
        seen = self._expect_get("/v1/collections")
        self.assertEqual(self.client.list_collections(), {})
        self.assertEqual(len(seen), 1)

    def test_get_collection(self):
        seen = self._expect_get("/v1/collections/7")
        self.assertEqual(self.client.get_collection(7), {})
        self.client.get_collection("7")
        self.assertEqual(len(seen), 2)

    def test_get_collection_content_whole_reads_json_lines(self):
        seen = self._expect_get("/v1/collections/3/content")
        self.assertEqual(
            self.client.get_collection_content(3),
            {
                "rows": [
                    {"sku": "A-1", "price": 1},
                    {"sku": "A-2", "price": 2},
                    {"sku": "A-3", "tags": ["a", "b"]},
                ]
            },
        )
        self.client.get_collection_content("3", keys=None, cursor=None, limit=None)
        self.assertEqual(len(seen), 2)

    def test_get_collection_content_whole_without_rows(self):
        # The API answers null for a collection with no rows.
        self.assertEqual(self.client.get_collection_content(4), {"rows": []})
        self.assertEqual(self.client.get_collection_content(5), {"rows": []})

    def test_get_collection_content_whole_one_row(self):
        # One row without a trailing newline, decoded as UTF-8.
        self.assertEqual(
            self.client.get_collection_content(6),
            {"rows": [{"sku": "A-1", "note": "caf\u00e9"}]},
        )

    def test_get_collection_content_page(self):
        seen = self._expect_get("/v1/collections/3/content?cursor=MS40%3D&limit=2")
        self.assertEqual(self.client.get_collection_content(3, cursor="MS40=", limit=2), {})

        self._expect_get("/v1/collections/3/content?limit=1")
        self.assertEqual(self.client.get_collection_content(3, limit=1), {})
        self.assertEqual(len(seen), 1)

    def test_get_collection_content_keys(self):
        seen = self._expect_get("/v1/collections/3/content?keys=B-2&keys=A-1&keys=a%2Cb+c")
        self.assertEqual(self.client.get_collection_content(3, keys=["B-2", "A-1", "a,b c"]), {})

        self._expect_get("/v1/collections/3/content?keys=A-1&cursor=MS40&limit=5")
        self.client.get_collection_content(3, keys=("A-1",), cursor="MS40", limit=5)
        self.assertEqual(len(seen), 1)

    def test_get_collection_content_requires_valid_keys(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for keys in ([], (), [""], ["A-1", None], [5], "A-1", {"A-1"}):
            with self.assertRaisesRegex(
                CustomerIOException, "^keys must be a non-empty list of non-empty strings$"
            ):
                self.client.get_collection_content(3, keys=keys)
        self.assertEqual(requests_seen, [])

    def test_get_collection_write(self):
        seen = self._expect_get("/v1/collections/7/writes/01JD8X4Q")
        self.assertEqual(self.client.get_collection_write(7, "01JD8X4Q"), {})
        self.assertEqual(len(seen), 1)

    def test_get_collection_sync(self):
        seen = self._expect_get("/v1/collections/7/sync")
        self.assertEqual(self.client.get_collection_sync(7), {})
        self.assertEqual(len(seen), 1)

    def test_get_collection_sync_rejects(self):
        seen = self._expect_get("/v1/collections/7/sync/rejects")
        self.assertEqual(self.client.get_collection_sync_rejects(7), {})

        self._expect_get("/v1/collections/7/sync/rejects?cursor=MS40%3D&limit=5")
        self.client.get_collection_sync_rejects(7, cursor="MS40=", limit=5)
        self.assertEqual(len(seen), 1)

    def test_list_collection_sources(self):
        seen = self._expect_get("/v1/collections/sources")
        self.assertEqual(self.client.list_collection_sources(), {})
        self.assertEqual(len(seen), 1)

    def test_get_collection_source(self):
        seen = self._expect_get("/v1/collections/sources/src_01")
        self.assertEqual(self.client.get_collection_source("src_01"), {})
        self.assertEqual(len(seen), 1)

    def test_collection_ids_are_escaped(self):
        seen = self._expect_get("/v1/collections/1%2F2%3F/writes/a%2Fb%3Fc")
        self.client.get_collection_write("1/2?", "a/b?c")

        self._expect_get("/v1/collections/sources/a%2F..%2Fb")
        self.client.get_collection_source("a/../b")
        self.assertEqual(len(seen), 1)

    def test_collection_methods_take_options_by_keyword_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for call in (
            lambda: self.client.get_collection_content(3, ["A-1"]),
            lambda: self.client.get_collection_sync_rejects(3, "MS40"),
        ):
            with self.assertRaises(TypeError):
                call()
        self.assertEqual(requests_seen, [])

    def test_collection_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        for missing in (None, ""):
            for method, args in (
                (c.get_collection, (missing,)),
                (c.get_collection_content, (missing,)),
                (c.get_collection_write, (missing, "01JD8X4Q")),
                (c.get_collection_sync, (missing,)),
                (c.get_collection_sync_rejects, (missing,)),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^collection_id is required$"):
                    method(*args)
            with self.assertRaisesRegex(CustomerIOException, "^write_id is required$"):
                c.get_collection_write(7, missing)
            with self.assertRaisesRegex(CustomerIOException, "^source_id is required$"):
                c.get_collection_source(missing)
        self.assertEqual(requests_seen, [])

    def test_collection_not_found(self):
        c = self.client
        for call in (
            lambda: c.get_collection(404),
            lambda: c.get_collection_content(404),
            lambda: c.get_collection_content(404, limit=2),
            lambda: c.get_collection_write(404, "01JD8X4Q"),
            lambda: c.get_collection_sync(404),
            lambda: c.get_collection_sync_rejects(404),
            lambda: c.get_collection_source("404"),
        ):
            with self.assertRaises(CustomerIOException) as ctx:
                call()
            self.assertEqual(ctx.exception.status_code, 404)

    def _expect_empty_post(self, url_suffix):
        """Checks the next requests are POSTs to ``url_suffix`` with no body."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertNotIn("Content-Type", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(
                request.url.endswith(url_suffix),
                f"url: {request.url} expected suffix: {url_suffix}",
            )

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_create_collection(self):
        collection = {
            "name": "products",
            "data": [{"sku": "A-100", "price": 19}, {"sku": "A-101", "price": 24}],
            "key_field": "sku",
            "delete_field": "deleted",
        }
        seen = self._expect_post("/v1/collections", collection)
        self.assertEqual(self.client.create_collection(collection), {})

        # Every field is sent as given, a url instead of rows included.
        by_url = {"name": "products", "url": "https://example.com/products.csv"}
        seen_url = self._expect_post("/v1/collections", by_url)
        self.client.create_collection(by_url)
        self.assertEqual((len(seen), len(seen_url)), (1, 1))

    def test_update_collection(self):
        seen = self._expect_put("/v1/collections/7", {"name": "catalog"})
        self.assertEqual(self.client.update_collection(7, {"name": "catalog"}), {})
        self.client.update_collection("7", {"name": "catalog"})

        # An empty string removes a field; the dict is sent as given.
        fields = {"key_field": "sku", "delete_field": ""}
        seen_fields = self._expect_put("/v1/collections/7", fields)
        self.client.update_collection(7, fields)
        self.assertEqual((len(seen), len(seen_fields)), (2, 1))

    def test_delete_collection(self):
        seen = self._expect_delete("/v1/collections/7")
        self.assertIsNone(self.client.delete_collection(7))
        self.assertIsNone(self.client.delete_collection("7"))

        seen_escaped = self._expect_delete("/v1/collections/1%2F2%3F")
        self.client.delete_collection("1/2?")
        self.assertEqual((len(seen), len(seen_escaped)), (2, 1))

    def test_update_collection_content(self):
        rows = [
            {"sku": "A-100", "price": 19},
            {"sku": "A-101", "tags": ["a", "b"]},
            {"sku": "A-102", "added": datetime(2024, 7, 1, tzinfo=timezone.utc)},
        ]
        sent = [rows[0], rows[1], {"sku": "A-102", "added": 1719792000}]
        seen = self._expect_put("/v1/collections/7/content", sent)
        self.assertEqual(self.client.update_collection_content(7, rows), {})
        self.assertTrue(seen[0].body.startswith(b"[{"))

        # An empty list replaces the rows with none.
        seen_empty = self._expect_put("/v1/collections/7/content", [])
        self.client.update_collection_content("7", [])
        self.assertEqual(seen_empty[0].body, b"[]")
        self.assertEqual((len(seen), len(seen_empty)), (1, 1))

        # A replace that doesn't finish in time answers 202 with the queued write.
        seen_queued = self._expect_put("/v1/collections/202/content", rows[:1])
        self.assertEqual(
            self.client.update_collection_content(202, rows[:1]),
            {"collection": {"id": 202}, "write": {"id": "01JD8X4Q", "state": "queued"}},
        )
        self.assertEqual(len(seen_queued), 1)

    def test_submit_collection_write(self):
        write = {"data": [{"sku": "A-100", "price": 21}, {"sku": "A-101", "deleted": True}]}
        seen = self._expect_post("/v1/collections/7/writes", write)
        result = self.client.submit_collection_write(7, write)
        self.assertEqual(result, {"write": {"id": "01JD8X4Q", "state": "queued"}})

        from_source = {"source_id": "01JD8X4Q", "path": "daily/products.csv"}
        seen_source = self._expect_post("/v1/collections/7/writes", from_source)
        self.client.submit_collection_write("7", from_source)
        self.assertEqual((len(seen), len(seen_source)), (1, 1))

    def test_set_collection_sync(self):
        sync = {"source_id": "01JD8X4Q", "prefix": "daily/", "poll_hours": 6}
        seen = self._expect_put("/v1/collections/7/sync", sync)
        self.assertEqual(self.client.set_collection_sync(7, sync), {})

        seen_minimal = self._expect_put("/v1/collections/7/sync", {"source_id": "01JD8X4Q"})
        self.client.set_collection_sync("7", {"source_id": "01JD8X4Q"})
        self.assertEqual((len(seen), len(seen_minimal)), (1, 1))

    def test_poll_collection_sync(self):
        seen = self._expect_empty_post("/v1/collections/7/sync/poll")
        self.assertEqual(self.client.poll_collection_sync(7), {})
        self.client.poll_collection_sync("7")
        self.assertEqual(len(seen), 2)

    def test_delete_collection_sync(self):
        seen = self._expect_delete("/v1/collections/7/sync")
        self.assertIsNone(self.client.delete_collection_sync(7))
        self.assertIsNone(self.client.delete_collection_sync("7"))
        self.assertEqual(len(seen), 2)

    def test_create_collection_source(self):
        source = {
            "name": "exports",
            "provider": "s3",
            "bucket": "example-bucket",
            "prefix": "imports",
            "region": "us-east-1",
            "credentials": {"access_key_id": "id", "secret_access_key": "secret"},
        }
        seen = self._expect_post("/v1/collections/sources", source)
        self.assertEqual(self.client.create_collection_source(source), {})
        self.assertEqual(len(seen), 1)

    def test_create_collection_source_requires_provider_and_credentials(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        source = {"name": "exports", "bucket": "example-bucket", "region": "us-east-1"}
        credentials = {"credentials": {"access_key_id": "id", "secret_access_key": "secret"}}
        for provider in ({}, {"provider": None}, {"provider": ""}, {"provider": "  "}):
            self._assert_refused(
                "provider must be s3, gcs or azure",
                self.client.create_collection_source,
                source | provider | credentials,
            )
        for provider, message in (
            ("s3", "an s3 source needs access_key_id and secret_access_key"),
            (" S3 ", "an s3 source needs access_key_id and secret_access_key"),
            ("gcs", "a gcs source needs service_account_key"),
            ("azure", "sas_url must be an https URL on blob.core.windows.net"),
            ("ftp", "provider must be s3, gcs or azure"),
        ):
            for missing in ({}, {"credentials": None}, {"credentials": {}}):
                self._assert_refused(
                    message,
                    self.client.create_collection_source,
                    source | {"provider": provider} | missing,
                )
        self.assertEqual(requests_seen, [])

    def test_create_collection_source_with_provider_and_credentials_sends_the_same_body(self):
        for source in (
            {
                "name": "exports",
                "provider": "gcs",
                "bucket": "example-bucket",
                "credentials": {"service_account_key": "{}"},
            },
            {
                "name": "exports",
                "provider": "azure",
                "credentials": {"sas_url": "https://example.blob.core.windows.net/c?sig=x"},
            },
        ):
            seen = self._expect_post("/v1/collections/sources", dict(source))
            self.assertEqual(self.client.create_collection_source(source), {})
            self.assertEqual(len(seen), 1)

    def test_check_collection_source(self):
        seen = self._expect_empty_post("/v1/collections/sources/src_01/check")
        self.assertEqual(self.client.check_collection_source("src_01"), {})

        seen_escaped = self._expect_empty_post("/v1/collections/sources/a%2F..%2Fb/check")
        self.client.check_collection_source("a/../b")
        self.assertEqual((len(seen), len(seen_escaped)), (1, 1))

    def test_delete_collection_source(self):
        seen = self._expect_delete("/v1/collections/sources/src_01")
        self.assertIsNone(self.client.delete_collection_source("src_01"))

        seen_escaped = self._expect_delete("/v1/collections/sources/a%2F..%2Fb")
        self.client.delete_collection_source("a/../b")
        self.assertEqual((len(seen), len(seen_escaped)), (1, 1))

    def test_collection_writes_check_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        for missing in (None, ""):
            for method, args in (
                (c.update_collection, (missing, {"name": "catalog"})),
                (c.delete_collection, (missing,)),
                (c.update_collection_content, (missing, [])),
                (c.submit_collection_write, (missing, {"data": []})),
                (c.set_collection_sync, (missing, {"source_id": "01JD8X4Q"})),
                (c.poll_collection_sync, (missing,)),
                (c.delete_collection_sync, (missing,)),
            ):
                with self.assertRaisesRegex(CustomerIOException, "^collection_id is required$"):
                    method(*args)
            for method in (c.check_collection_source, c.delete_collection_source):
                with self.assertRaisesRegex(CustomerIOException, "^source_id is required$"):
                    method(missing)
        for not_a_dict in (None, "products", [("name", "products")]):
            for method, args, name in (
                (c.create_collection, (not_a_dict,), "collection"),
                (c.update_collection, (7, not_a_dict), "updates"),
                (c.submit_collection_write, (7, not_a_dict), "write"),
                (c.set_collection_sync, (7, not_a_dict), "sync"),
                (c.create_collection_source, (not_a_dict,), "source"),
            ):
                with self.assertRaisesRegex(CustomerIOException, f"^{name} must be a dict$"):
                    method(*args)
        for not_a_list in (None, {"sku": "A-100"}, ({"sku": "A-100"},), "A-100"):
            with self.assertRaisesRegex(CustomerIOException, "^content must be a list$"):
                c.update_collection_content(7, not_a_list)
        for name in (None, "", 5):
            for method in (c.create_collection, c.create_collection_source):
                with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
                    method({"name": name})
                with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
                    method({"provider": "s3"})
        for source_id in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^source_id is required$"):
                c.set_collection_sync(7, {"source_id": source_id})
        with self.assertRaisesRegex(CustomerIOException, "^source_id is required$"):
            c.set_collection_sync(7, {"prefix": "daily/"})
        self.assertEqual(requests_seen, [])

    def test_collection_writes_not_found(self):
        c = self.client
        for call in (
            lambda: c.delete_collection(404),
            lambda: c.delete_collection_sync(404),
            lambda: c.delete_collection_source("404"),
        ):
            with self.assertRaises(CustomerIOException) as ctx:
                call()
            self.assertEqual(ctx.exception.status_code, 404)

    def test_update_customer_optouts(self):
        optouts = [
            {"from": "+15551234567", "optout": True, "channel": "sms"},
            {"from": "+15557654321", "optout": False},
        ]
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/customers/a%2Fb/optouts",
                    "body": {"optouts": optouts},
                },
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.update_customer_optouts("a/b", optouts))
        self.assertEqual(len(requests_seen), 1)

    def test_update_customer_optouts_error_status(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.update_customer_optouts(
                "missing", [{"from": "+15551234567", "optout": True}]
            )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_update_customer_optouts_requires_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        entry = {"from": "+15551234567", "optout": True}

        for customer_id in (None, ""):
            with self.assertRaises(CustomerIOException):
                self.client.update_customer_optouts(customer_id, [entry])
        for optouts in (None, [], entry):
            with self.assertRaises(CustomerIOException):
                self.client.update_customer_optouts(5, optouts)
        self.assertEqual(requests_seen, [])

    def _multipart_parts(self, request):
        """Parses a multipart/form-data request body into {field name: part}."""
        content_type = request.headers["Content-Type"]
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="), content_type)
        message = BytesParser(policy=HTTP).parsebytes(
            b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + request.body
        )
        return {
            part.get_param("name", header="content-disposition"): part
            for part in message.iter_parts()
        }

    def _expect_upload(self):
        """Checks the next requests are POSTs to /v1/assets/files; returns them."""
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(request.url.endswith("/v1/assets/files"), request.url)

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_list_assets(self):
        seen = self._expect_get("/v1/assets")
        self.assertEqual(self.client.list_assets(), {})

        self._expect_get(
            "/v1/assets?parent_folder_id=12&direct_descendants_only=true&page=2&limit=50"
        )
        self.client.list_assets(parent_folder_id=12, direct_descendants_only=True, page=2, limit=50)

        self._expect_get("/v1/assets?parent_folder_id=0&direct_descendants_only=false")
        self.client.list_assets(parent_folder_id=0, direct_descendants_only=False)
        self.assertEqual(len(seen), 1)

    def test_get_asset(self):
        seen = self._expect_get("/v1/assets/files/7")
        self.assertEqual(self.client.get_asset(7), {})
        self.client.get_asset("7")
        self.assertEqual(len(seen), 2)

        self._expect_get("/v1/assets/files/a%2Fb")
        self.client.get_asset("a/b")

    def test_create_asset(self):
        seen = self._expect_upload()
        png = b"\x89PNG\r\n\x1a\n-not-really-a-png"
        self.assertEqual(self.client.create_asset(png, "banner.png"), {})
        self.assertEqual(len(seen), 1)

        parts = self._multipart_parts(seen[0])
        self.assertEqual(list(parts), ["file"])
        self.assertEqual(parts["file"].get_filename(), "banner.png")
        self.assertEqual(parts["file"]["Content-Type"], "image/png")
        self.assertEqual(parts["file"].get_payload(decode=True), png)

    def test_create_asset_with_options(self):
        seen = self._expect_upload()
        self.client.create_asset(
            io.BytesIO(b"%PDF-1.4"),
            "terms.v2.PDF",
            name="Terms",
            parent_folder_id=12,
        )
        parts = self._multipart_parts(seen[0])
        self.assertEqual(sorted(parts), ["file", "name", "parent_folder_id"])
        self.assertEqual(parts["file"].get_filename(), "terms.v2.PDF")
        self.assertEqual(parts["file"]["Content-Type"], "application/pdf")
        self.assertEqual(parts["file"].get_payload(decode=True), b"%PDF-1.4")
        self.assertEqual(parts["name"].get_payload(decode=True), b"Terms")
        self.assertEqual(parts["parent_folder_id"].get_payload(decode=True), b"12")

        self.client.create_asset(
            b"GIF89a", "logo.jpg", content_type="image/gif", parent_folder_id=0
        )
        parts = self._multipart_parts(seen[1])
        self.assertEqual(parts["file"]["Content-Type"], "image/gif")
        self.assertEqual(parts["parent_folder_id"].get_payload(decode=True), b"0")
        self.assertNotIn("name", parts)

    def test_create_asset_without_known_extension(self):
        seen = self._expect_upload()
        for filename in ("notes.txt", "banner", "archive."):
            self.client.create_asset(b"data", filename)
        self.assertEqual(len(seen), 3)
        for request in seen:
            self.assertIsNone(self._multipart_parts(request)["file"]["Content-Type"])

    def test_create_asset_requires_data_and_filename(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        with self.assertRaisesRegex(CustomerIOException, "^data is required$"):
            self.client.create_asset(None, "banner.png")
        for filename in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^filename is required$"):
                self.client.create_asset(b"data", filename)
        self.assertEqual(requests_seen, [])

    def _expect_update(self, url_suffix, body):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "PUT",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": url_suffix,
                    "body": body,
                },
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def _expect_delete(self, url_suffix):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "DELETE")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            self.assertTrue(request.url.endswith(url_suffix), request.url)
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        return requests_seen

    def test_update_asset(self):
        seen = self._expect_update("/v1/assets/files/7", {"name": "hero.png"})
        self.assertIsNone(self.client.update_asset(7, {"name": "hero.png"}))

        self._expect_update("/v1/assets/files/7", {"parent_folder_id": None})
        self.assertIsNone(self.client.update_asset("7", {"parent_folder_id": None}))
        self.assertEqual(len(seen), 1)

    def test_delete_asset(self):
        seen = self._expect_delete("/v1/assets/files/7")
        self.assertIsNone(self.client.delete_asset(7))
        self.assertEqual(len(seen), 1)

    def test_list_asset_folders(self):
        seen = self._expect_get("/v1/assets/folders")
        self.assertEqual(self.client.list_asset_folders(), {})

        self._expect_get(
            "/v1/assets/folders?parent_folder_id=12&direct_descendants_only=true&page=3&limit=10"
        )
        self.client.list_asset_folders(
            parent_folder_id=12, direct_descendants_only=True, page=3, limit=10
        )
        self.assertEqual(len(seen), 1)

    def test_get_asset_folder(self):
        seen = self._expect_get("/v1/assets/folders/12")
        self.assertEqual(self.client.get_asset_folder(12), {})
        self.assertEqual(len(seen), 1)

    def test_create_asset_folder(self):
        requests_seen = []
        folder = {"name": "Banners", "parent_folder_id": 12}

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/assets/folders",
                    "body": folder,
                },
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.create_asset_folder(folder), {})
        self.assertEqual(len(requests_seen), 1)

    def test_update_asset_folder(self):
        seen = self._expect_update("/v1/assets/folders/12", {"name": "Hero", "parent_folder_id": 3})
        self.assertIsNone(
            self.client.update_asset_folder(12, {"name": "Hero", "parent_folder_id": 3})
        )
        self.assertEqual(len(seen), 1)

    def test_delete_asset_folder(self):
        seen = self._expect_delete("/v1/assets/folders/12")
        self.assertIsNone(self.client.delete_asset_folder(12))
        self.assertEqual(len(seen), 1)

    def test_asset_writes_check_bodies(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for bad in (None, "name", ["name"]):
            with self.assertRaisesRegex(CustomerIOException, "^folder must be a dict$"):
                self.client.create_asset_folder(bad)
            with self.assertRaisesRegex(CustomerIOException, "^updates must be a dict$"):
                self.client.update_asset(7, bad)
            with self.assertRaisesRegex(CustomerIOException, "^updates must be a dict$"):
                self.client.update_asset_folder(12, bad)
        for folder in ({}, {"name": ""}, {"name": None}, {"parent_folder_id": 3}):
            with self.assertRaisesRegex(CustomerIOException, "^name is required$"):
                self.client.create_asset_folder(folder)
        self.assertEqual(requests_seen, [])

    def test_asset_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        for missing in (None, ""):
            for method, args, name in (
                (c.get_asset, (), "asset_id"),
                (c.update_asset, ({"name": "x"},), "asset_id"),
                (c.delete_asset, (), "asset_id"),
                (c.get_asset_folder, (), "folder_id"),
                (c.update_asset_folder, ({"name": "x"},), "folder_id"),
                (c.delete_asset_folder, (), "folder_id"),
            ):
                with self.assertRaisesRegex(CustomerIOException, f"^{name} is required$"):
                    method(missing, *args)
        self.assertEqual(requests_seen, [])

    def test_list_sender_identities(self):
        seen = self._expect_get("/v1/sender_identities")
        self.assertEqual(self.client.list_sender_identities(), {})

        self._expect_get("/v1/sender_identities?start=MTI%3D&limit=50&sort=desc&hidden=true")
        self.client.list_sender_identities(start="MTI=", limit=50, sort="desc", hidden=True)

        self._expect_get("/v1/sender_identities?hidden=false")
        self.client.list_sender_identities(hidden=False)

        self._expect_get("/v1/sender_identities?limit=1&sort=asc")
        self.client.list_sender_identities(limit=1, sort="asc")
        self.assertEqual(len(seen), 1)

    def test_get_sender_identity(self):
        seen = self._expect_get("/v1/sender_identities/7")
        self.assertEqual(self.client.get_sender_identity(7), {})
        self.client.get_sender_identity("7")
        self.assertEqual(len(seen), 2)

        self._expect_get("/v1/sender_identities/a%2Fb")
        self.client.get_sender_identity("a/b")

    def test_get_sender_identity_used_by(self):
        seen = self._expect_get("/v1/sender_identities/7/used_by")
        self.assertEqual(self.client.get_sender_identity_used_by(7), {})
        self.assertEqual(len(seen), 1)

        self._expect_get("/v1/sender_identities/5/used_by")
        self.assertEqual(
            self.client.get_sender_identity_used_by("5"),
            {"campaigns": [301, 302], "sent_newsletters": None, "draft_newsletters": [77]},
        )

    def test_sender_identity_not_found(self):
        c = self.client
        for call in (
            lambda: c.get_sender_identity(404),
            lambda: c.get_sender_identity_used_by(404),
        ):
            with self.assertRaises(CustomerIOException) as ctx:
                call()
            self.assertEqual(ctx.exception.status_code, 404)

    def test_sender_identity_methods_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            for method in (
                self.client.get_sender_identity,
                self.client.get_sender_identity_used_by,
            ):
                with self.assertRaisesRegex(CustomerIOException, "^sender_id is required$"):
                    method(missing)
        self.assertEqual(requests_seen, [])

    def test_list_subscription_topics(self):
        seen = self._expect_get("/v1/subscription_topics")
        self.assertEqual(self.client.list_subscription_topics(), {})
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

    def test_list_subscription_channels(self):
        seen = self._expect_get("/v1/subscription_channels")
        self.assertEqual(self.client.list_subscription_channels(), {})
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

    def test_get_subscription_center_token(self):
        seen = self._expect_get("/v1/subscription_center/5/token")
        self.assertEqual(self.client.get_subscription_center_token(5), {})
        self.client.get_subscription_center_token("5")
        self.assertEqual(len(seen), 2)

        self._expect_get("/v1/subscription_center/a%2Fb%20c/token")
        self.client.get_subscription_center_token("a/b c")

    def test_get_subscription_center_token_unknown_customer(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.get_subscription_center_token("400")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_get_subscription_center_token_requires_customer_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for missing in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^customer_id is required$"):
                self.client.get_subscription_center_token(missing)
        self.assertEqual(requests_seen, [])

    def test_list_ip_addresses(self):
        seen = self._expect_get("/v1/info/ip_addresses")
        self.assertEqual(self.client.list_ip_addresses(), {})
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

    def test_search_suppression(self):
        seen = self._expect_get("/v1/esp/search_suppression/person%40example.com")
        self.assertEqual(self.client.search_suppression("person@example.com"), {})
        self.assertEqual(len(seen), 1)

        self._expect_get("/v1/esp/search_suppression/a%2Fb%20c%40example.com")
        self.client.search_suppression("a/b c@example.com")

    def test_list_suppressions(self):
        seen = self._expect_get("/v1/esp/suppression/bounces")
        self.assertEqual(self.client.list_suppressions("bounces"), {})
        self.assertEqual(len(seen), 1)

        self._expect_get(
            "/v1/esp/suppression/spam_reports?limit=50&offset=100&domain=mail.example.com"
        )
        self.client.list_suppressions(
            "spam_reports", limit=50, offset=100, domain="mail.example.com"
        )

        self._expect_get("/v1/esp/suppression/blocks?offset=0")
        self.client.list_suppressions("blocks", offset=0)

    def test_list_domain_suppressions(self):
        seen = self._expect_get("/v1/esp/domains/mail.example.com/suppression/bounces")
        self.assertEqual(self.client.list_domain_suppressions("mail.example.com", "bounces"), {})
        self.assertEqual(len(seen), 1)

        self._expect_get(
            "/v1/esp/domains/mail.example.com/suppression/spam_reports"
            "?limit=10&email=person%40example.com&start=YWJj%3D"
        )
        self.client.list_domain_suppressions(
            "mail.example.com", "spam_reports", limit=10, email="person@example.com", start="YWJj="
        )

        self._expect_get("/v1/esp/domains/a%2Fb/suppression/bounces")
        self.client.list_domain_suppressions("a/b", "bounces")

    def test_list_domain_suppressions_unknown_domain(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.list_domain_suppressions("missing.example.com", "bounces")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_create_suppression(self):
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            request = resp.request
            requests_seen.append(request)
            self.assertEqual(request.method, "POST")
            self.assertIsNone(request.body)
            self.assertEqual(request.headers["Authorization"], "Bearer app_api_key")
            suffix = "/v1/esp/suppression/bounces/person%40example.com"
            self.assertTrue(
                request.url.endswith(suffix), f"url: {request.url} expected suffix: {suffix}"
            )

        self.client.http.hooks = dict(response=check_request)
        self.assertEqual(self.client.create_suppression("bounces", "person@example.com"), {})
        self.assertEqual(len(requests_seen), 1)

    def test_delete_suppression(self):
        seen = self._expect_delete("/v1/esp/suppression/spam_reports/person%40example.com")
        self.assertIsNone(self.client.delete_suppression("spam_reports", "person@example.com"))
        self.assertEqual(len(seen), 1)

    def test_delete_suppression_read_only_type(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.delete_suppression("blocks", "person@example.com")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_esp_methods_require_args(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        c = self.client
        domain, email = "mail.example.com", "a@example.com"
        for missing in (None, ""):
            for method, args, name in (
                (c.search_suppression, (missing,), "email"),
                (c.list_suppressions, (missing,), "suppression_type"),
                (c.list_domain_suppressions, (missing, "bounces"), "domain"),
                (c.list_domain_suppressions, (domain, missing), "suppression_type"),
                (c.create_suppression, (missing, email), "suppression_type"),
                (c.create_suppression, ("bounces", missing), "email"),
                (c.delete_suppression, (missing, email), "suppression_type"),
                (c.delete_suppression, ("bounces", missing), "email"),
            ):
                with self.assertRaisesRegex(CustomerIOException, f"^{name} is required$"):
                    method(*args)
        self.assertEqual(requests_seen, [])

    def test_batch_update_attributes(self):
        attributes = [
            {"name": "plan", "description": "Subscription plan"},
            {"name": "ssn", "privacy_level": 1},
            {"name": "total", "object_type_id": 1},
        ]
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/data_index/attributes",
                    "body": {"attributes": attributes},
                },
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.batch_update_attributes(attributes))
        self.assertEqual(len(requests_seen), 1)

    def test_batch_update_events(self):
        events = [{"name": "purchase", "description": "Completed a purchase"}, {"name": "login"}]
        requests_seen = []

        def check_request(resp, *args, **kwargs):
            requests_seen.append(resp.request)
            self._check_request(
                resp,
                rq={
                    "method": "POST",
                    "authorization": "Bearer app_api_key",
                    "content_type": "application/json",
                    "url_suffix": "/v1/data_index/events",
                    "body": {"events": events},
                },
            )
            self.assertEqual(resp.status_code, 204)

        self.client.http.hooks = dict(response=check_request)
        self.assertIsNone(self.client.batch_update_events(events))
        self.assertEqual(len(requests_seen), 1)

    def test_batch_update_data_index_error_status(self):
        for method in (self.client.batch_update_attributes, self.client.batch_update_events):
            with self.assertRaises(CustomerIOException) as ctx:
                method([{"description": "no name"}])
            self.assertEqual(ctx.exception.status_code, 422)

    def test_batch_update_data_index_requires_list_of_dicts(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for method, name in (
            (self.client.batch_update_attributes, "attributes"),
            (self.client.batch_update_events, "events"),
        ):
            for items in (None, [], {"name": "plan"}, ["plan"], [{"name": "plan"}, None]):
                with self.assertRaisesRegex(
                    CustomerIOException, f"^{name} must be a non-empty list of dicts$"
                ):
                    method(items)
        self.assertEqual(requests_seen, [])

    def test_list_workspaces(self):
        seen = self._expect_get("/v1/workspaces")
        self.assertEqual(self.client.list_workspaces(), WORKSPACES)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

    def test_list_audit_logs(self):
        seen = self._expect_get("/v1/audit_logs")
        self.assertEqual(self.client.list_audit_logs(), AUDIT_LOG_PAGE)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

        self._expect_get(
            "/v1/audit_logs?limit=50&sort_order=asc&cursor=9000&user_id=7"
            "&service_account_id=3&ip_addr=192.0.2.&start_time=2026-11-01T00%3A00%3A00Z"
            "&end_time=2026-11-02T00%3A00%3A00Z&object_type=Segment&object_id=12"
            "&action=updated&attribute_name=name"
        )
        self.client.list_audit_logs(
            limit=50,
            sort_order="asc",
            cursor=9000,
            user_id=7,
            service_account_id=3,
            ip_addr="192.0.2.",
            start_time="2026-11-01T00:00:00Z",
            end_time="2026-11-02T00:00:00Z",
            object_type="Segment",
            object_id="12",
            action="updated",
            attribute_name="name",
        )

        self._expect_get("/v1/audit_logs?object_type=CampaignAction&campaign_id=5")
        self.client.list_audit_logs(object_type="CampaignAction", campaign_id=5)

        self._expect_get("/v1/audit_logs?object_type=Campaign&campaign_type=triggered_broadcast")
        self.client.list_audit_logs(object_type="Campaign", campaign_type="triggered_broadcast")

    def test_get_audit_log(self):
        seen = self._expect_get("/v1/audit_logs/9001")
        self.assertEqual(self.client.get_audit_log(9001), AUDIT_LOG)
        self.assertEqual(len(seen), 1)

        self._expect_get("/v1/audit_logs/a%2Fb")
        self.client.get_audit_log("a/b")

    def test_get_audit_log_not_found(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.get_audit_log(404)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_list_account_audit_logs(self):
        seen = self._expect_get("/v1/account/audit_logs")
        self.assertEqual(self.client.list_account_audit_logs(), AUDIT_LOG_PAGE)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("?", seen[0].url)

        self._expect_get(
            "/v1/account/audit_logs?limit=100&sort_order=desc&cursor=9001&user_id=7"
            "&service_account_id=3&ip_addr=198.51.100.1&start_time=2026-11-01T00%3A00%3A00Z"
            "&end_time=2026-11-02T00%3A00%3A00Z&object_type=User&object_id=7"
            "&action=created&attribute_name=email"
        )
        self.client.list_account_audit_logs(
            limit=100,
            sort_order="desc",
            cursor=9001,
            user_id=7,
            service_account_id=3,
            ip_addr="198.51.100.1",
            start_time="2026-11-01T00:00:00Z",
            end_time="2026-11-02T00:00:00Z",
            object_type="User",
            object_id="7",
            action="created",
            attribute_name="email",
        )

    def test_list_account_audit_logs_has_no_campaign_filters(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for option in ("campaign_id", "campaign_type"):
            with self.assertRaises(TypeError):
                self.client.list_account_audit_logs(**{option: 5})
        self.assertEqual(requests_seen, [])

    def test_get_account_audit_log(self):
        seen = self._expect_get("/v1/account/audit_logs/9001")
        self.assertEqual(self.client.get_account_audit_log("9001"), AUDIT_LOG)
        self.assertEqual(len(seen), 1)

    def test_account_audit_logs_without_access(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.get_account_audit_log(403)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_audit_log_lists_take_keywords_only(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for method in (self.client.list_audit_logs, self.client.list_account_audit_logs):
            with self.assertRaises(TypeError):
                method(20)
        self.assertEqual(requests_seen, [])

    def test_audit_log_lookups_require_ids(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for audit_log_id in (None, ""):
            for method in (self.client.get_audit_log, self.client.get_account_audit_log):
                with self.assertRaises(CustomerIOException):
                    method(audit_log_id)
        self.assertEqual(requests_seen, [])

    def test_start_live_notification(self):
        request = {
            "identifiers": {"id": "user_123"},
            "notification_type": "io.customer.livenotifications.segments",
            "attributes": {"header": "Order 1001"},
            "content_state": {"status": "Packed", "segmentsTotal": 4, "segmentsComplete": 1},
            "device_id": "made-up-device-token",
            "platform": "ios",
            "app_identifier": "com.example.app",
            "push_payload": {"alert": {"title": "Order 1001", "body": "Packed", "sound": "ping"}},
            "deep_link": "example://orders/1001",
            "expiration": 1764568800,
        }
        seen = self._expect_post("/v1/live_notifications/start", request)
        self.assertEqual(
            self.client.start_live_notification(request),
            {"instance_id": LIVE_NOTIFICATION["instance_id"]},
        )
        self.assertEqual(len(seen), 1)

        for identifiers in (
            {"email": "person@example.com"},
            {"phone": "+15555550100"},
            {"internal": "a1b2c3d4e5f60718"},
        ):
            request = {
                "identifiers": identifiers,
                "notification_type": "io.customer.livenotifications.segments",
                "attributes": {"header": "Order 1001"},
                "content_state": {"status": "Packed"},
            }
            self._expect_post("/v1/live_notifications/start", request)
            self.client.start_live_notification(request)

    def test_start_live_notification_checks_request(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for request in (None, "user_123", [("identifiers", {"id": "x"})]):
            with self.assertRaisesRegex(CustomerIOException, "^request is required$"):
                self.client.start_live_notification(request)
        for identifiers in (None, "user_123", ["id", "x"]):
            with self.assertRaisesRegex(CustomerIOException, "^identifiers is required$"):
                self.client.start_live_notification(
                    {"identifiers": identifiers, "notification_type": "t"}
                )
        with self.assertRaisesRegex(CustomerIOException, "^identifiers is required$"):
            self.client.start_live_notification({"notification_type": "t"})
        for notification_type in (None, "", 5):
            with self.assertRaisesRegex(CustomerIOException, "^notification_type is required$"):
                self.client.start_live_notification(
                    {"identifiers": {"id": "x"}, "notification_type": notification_type}
                )
        with self.assertRaisesRegex(CustomerIOException, "^notification_type is required$"):
            self.client.start_live_notification({"identifiers": {"id": "x"}})
        self.assertEqual(requests_seen, [])

    def test_start_live_notification_requires_attributes_and_content_state(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        base = {"identifiers": {"id": "user_123"}, "notification_type": "com.example.order"}
        attributes = {"attributes": {"header": "Order 1001"}}
        content_state = {"content_state": {"status": "Packed"}}
        for missing in ({}, {"attributes": None}, {"attributes": {}}):
            self._assert_refused(
                "attributes is required to start a live notification",
                self.client.start_live_notification,
                base | missing | content_state,
            )
        for missing in ({}, {"content_state": None}, {"content_state": {}}):
            self._assert_refused(
                "content_state is required to start a live notification",
                self.client.start_live_notification,
                base | attributes | missing,
            )
        self._assert_refused(
            "attributes is required to start a live notification",
            self.client.start_live_notification,
            base,
        )
        self.assertEqual(requests_seen, [])

        request = base | attributes | content_state
        seen = self._expect_post("/v1/live_notifications/start", dict(request))
        self.client.start_live_notification(request)
        self.assertEqual(len(seen), 1)

    def test_update_live_notification(self):
        request = {
            "instance_id": LIVE_NOTIFICATION["instance_id"],
            "content_state": {"status": "Out for delivery", "segmentsComplete": 3},
            "attributes": {"header": "Order 1001"},
            "push_payload": {"alert": {"title": "Order 1001", "body": "On its way"}},
            "deep_link": "example://orders/1001",
        }
        seen = self._expect_post("/v1/live_notifications/update", request)
        self.assertEqual(
            self.client.update_live_notification(request),
            {"instance_id": LIVE_NOTIFICATION["instance_id"]},
        )
        self.assertEqual(len(seen), 1)

    def test_end_live_notification(self):
        request = {"instance_id": LIVE_NOTIFICATION["instance_id"]}
        seen = self._expect_post("/v1/live_notifications/end", request)
        self.assertEqual(
            self.client.end_live_notification(request),
            {"instance_id": LIVE_NOTIFICATION["instance_id"]},
        )
        self.assertEqual(len(seen), 1)

        request = {
            "instance_id": LIVE_NOTIFICATION["instance_id"],
            "content_state": {"status": "Delivered"},
            "attributes": {"header": "Order 1001"},
            "push_payload": {"alert": {"title": "Order 1001", "body": "Delivered"}},
            "deep_link": "example://orders/1001",
        }
        self._expect_post("/v1/live_notifications/end", request)
        self.client.end_live_notification(request)

    def test_update_and_end_live_notification_require_instance_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for method in (self.client.update_live_notification, self.client.end_live_notification):
            for request in (None, "01JD8X4Q0000000000000000AB"):
                with self.assertRaisesRegex(CustomerIOException, "^request is required$"):
                    method(request)
            for instance_id in (None, "", 5):
                with self.assertRaisesRegex(CustomerIOException, "^instance_id is required$"):
                    method({"instance_id": instance_id, "content_state": {"status": "x"}})
            with self.assertRaisesRegex(CustomerIOException, "^instance_id is required$"):
                method({"content_state": {"status": "x"}})
        self.assertEqual(requests_seen, [])

    def test_get_live_notification(self):
        seen = self._expect_get(f"/v1/live_notifications/{LIVE_NOTIFICATION['instance_id']}")
        self.assertEqual(
            self.client.get_live_notification(LIVE_NOTIFICATION["instance_id"]), LIVE_NOTIFICATION
        )
        self.assertEqual(len(seen), 1)

        self._expect_get("/v1/live_notifications/a%2Fb")
        self.client.get_live_notification("a/b")

    def test_get_live_notification_not_found(self):
        with self.assertRaises(CustomerIOException) as ctx:
            self.client.get_live_notification("404")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_get_live_notification_requires_instance_id(self):
        requests_seen = []
        self.client.http.hooks = dict(response=lambda resp, *a, **k: requests_seen.append(resp))
        for instance_id in (None, ""):
            with self.assertRaisesRegex(CustomerIOException, "^instance_id is required$"):
                self.client.get_live_notification(instance_id)
        self.assertEqual(requests_seen, [])


if __name__ == "__main__":
    unittest.main()
