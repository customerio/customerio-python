import json
import ssl
import threading
import time
import unittest
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, HTTPServer


def create_ssl_context():
    """Create SSL context for Python 3.12+ compatibility"""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # Disable hostname and certificate verification for self-signed certs
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    # Allow weaker ciphers for test compatibility
    with suppress(ssl.SSLError):
        context.set_ciphers("DEFAULT@SECLEVEL=1")
    return context


request_counts = {}

COLLECTION_CONTENT = {
    "/v1/collections/3/content": (
        '{"sku":"A-1","price":1}\n{"sku":"A-2","price":2}\n\n{"sku":"A-3","tags":["a","b"]}\n'
    ),
    "/v1/collections/4/content": "null",
    "/v1/collections/5/content": "",
    "/v1/collections/6/content": '{"sku":"A-1","note":"caf\u00e9"}',
}

WORKSPACES = {
    "workspaces": [
        {
            "id": 101,
            "name": "Workspace 1",
            "messages_sent": 250,
            "billable_messages_sent": 120,
            "people": 40,
            "object_types": 2,
            "objects": 9,
        },
        {
            "id": 102,
            "name": "Workspace 2",
            "messages_sent": 0,
            "billable_messages_sent": 0,
            "people": 0,
            "object_types": 0,
            "objects": 0,
        },
    ]
}

AUDIT_LOG = {
    "data": {
        "id": 9001,
        "timestamp": 1764547200,
        "account_id": 0,
        "user_id": 7,
        "ip_addr": "192.0.2.10",
        "object_type": "Segment",
        "object_id": "12",
        "version": 2,
        "action": "Updated",
        "data": {"name": "Made-up segment"},
        "changed_from": {"name": "Old name"},
        "changed_to": {"name": "Made-up segment"},
    },
    "user": {"user_id": 7, "email": "teammate@example.com"},
}

AUDIT_LOG_PAGE = {
    "data": [AUDIT_LOG["data"]],
    "users": [AUDIT_LOG["user"]],
    "pagination": {"limit": 20, "sort_order": "desc", "next_cursor": 0},
}

LIVE_NOTIFICATION = {
    "instance_id": "01JD8X4Q0000000000000000AB",
    "notification_type": "io.customer.livenotifications.segments",
    "platform": "android",
    "state": "active",
    "failure_reason": None,
    "started_at": 1764547200,
    "ended_at": None,
    "expires_at": 1764568800,
    "last_delivery": {
        "id": "made-up-delivery",
        "operation": "start",
        "status": "sent",
        "source": "api",
        "created_at": 1764547200,
    },
}

ACCOUNT_REGION = {"url": "https://track.customer.io", "region": "us", "environment_id": 3}


class Handler(BaseHTTPRequestHandler):
    """Handler definition for the testing server instance.

    This handler returns without setting response status code which causes
    httplib to raise BadStatusLine exception.
    The handler reads the post body and fails for the `fail_count` specified.
    After sending specified number of bad responses will sent a valid response.
    """

    def do_DELETE(self):
        # Snippet deletes answer 204 No Content; the name "in use" answers 400.
        if self.path.startswith("/v1/snippets/"):
            if self.path == "/v1/snippets/in%20use":
                response_body = bytes(
                    '{"errors":[{"detail":"unable to delete snippet in use","status":"400"}]}',
                    "utf-8",
                )
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        # Reporting webhook deletes answer 204 No Content; the id 404 answers 404, and
        # the id 200 falls through to the empty 200 below.
        if self.path.startswith("/v1/reporting_webhooks/") and not self.path.endswith("/200"):
            if self.path == "/v1/reporting_webhooks/404":
                response_body = bytes('{"errors":[{"detail":"not found","status":"404"}]}', "utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        # One-time send deletes, translations included, answer 204 No Content.
        if self.path.startswith("/v1/newsletters/"):
            self.send_response(204)
            self.end_headers()
            return

        # Asset and asset folder deletes answer 204 No Content.
        if self.path.startswith("/v1/assets/"):
            self.send_response(204)
            self.end_headers()
            return

        # ESP suppression deletes answer 204 No Content; the read-only blocks list
        # answers 400.
        if self.path.startswith("/v1/esp/suppression/"):
            if self.path.startswith("/v1/esp/suppression/blocks/"):
                response_body = bytes('{"errors":[{"detail":"read-only","status":"400"}]}', "utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        # Collection, sync and source deletes answer 204 No Content; the collection and
        # source id 404 answer 404.
        if self.path.startswith("/v1/collections/"):
            if self.path.startswith(("/v1/collections/404", "/v1/collections/sources/404")):
                response_body = bytes('{"errors":[{"detail":"not found","status":"404"}]}', "utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        # Whole-collection reads answer JSON Lines, one row per line, or null for a
        # collection with no rows; the collection and source id 404 answer 404.
        # Sender identity 404 answers 404 (unknown or unused sender), and sender 5's
        # usage has null lists, as the API sends for a list with nothing in it.
        if self.path.startswith(
            ("/v1/collections/404", "/v1/collections/sources/404", "/v1/sender_identities/404")
        ):
            response_body = bytes('{"errors":[{"detail":"not found","status":"404"}]}', "utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        if self.path in COLLECTION_CONTENT:
            response_body = bytes(COLLECTION_CONTENT[self.path], "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        if self.path == "/v1/sender_identities/5/used_by":
            usage = {"campaigns": [301, 302], "sent_newsletters": None, "draft_newsletters": [77]}
            response_body = bytes(json.dumps(usage), "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # Audit log lookups for the id 404 answer 404, and account audit log reads for
        # the id 403 answer 403, as the API does for a key without audit log access.
        if self.path in ("/v1/audit_logs/404", "/v1/account/audit_logs/403"):
            status = int(self.path[-3:])
            response_body = bytes(f'{{"errors":[{{"status":"{status}"}}]}}', "utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # Audit log lists answer one made-up page, and lookups one made-up entry.
        if self.path.startswith(("/v1/audit_logs", "/v1/account/audit_logs")):
            path = self.path.split("?")[0]
            body = AUDIT_LOG_PAGE if path.endswith("/audit_logs") else AUDIT_LOG
            response_body = bytes(json.dumps(body), "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # Live notification lookups answer one made-up status; the id 404 answers 404.
        if self.path.startswith("/v1/live_notifications/"):
            status = 404 if self.path == "/v1/live_notifications/404" else 200
            body = {"errors": [{"status": "404"}]} if status == 404 else LIVE_NOTIFICATION
            response_body = bytes(json.dumps(body), "utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # The Track API's account region answers a made-up US workspace.
        if self.path == "/api/v1/accounts/region":
            response_body = bytes(json.dumps(ACCOUNT_REGION), "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # The workspace list answers two made-up workspaces with their counts.
        if self.path == "/v1/workspaces":
            response_body = bytes(json.dumps(WORKSPACES), "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # ESP suppressions on the domain missing.example.com answer 404, as the API does
        # for a domain that isn't one of the workspace's sending domains.
        if self.path.startswith("/v1/esp/domains/missing.example.com/"):
            response_body = bytes('{"errors":[{"detail":"not found","status":"404"}]}', "utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        # Subscription center token for customer 400 answers 400, as the API does for
        # an id that matches nobody.
        if self.path == "/v1/subscription_center/400/token":
            response_body = bytes('{"errors":[{"detail":"bad request","status":"400"}]}', "utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return

        response_body = bytes("{}", "utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def do_POST(self):
        # Asset uploads and folder creates: read the body before answering.
        if self.path.startswith("/v1/assets/"):
            self.rfile.read(int(self.headers.get("content-length", 0)))

        # Collection writes and sync polls are queued and answer 202 Accepted.
        if self.path.startswith("/v1/collections/") and self.path.endswith("/writes"):
            response_body = bytes('{"write":{"id":"01JD8X4Q","state":"queued"}}', "utf-8")
            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return
        if self.path.startswith("/v1/collections/") and self.path.endswith("/sync/poll"):
            response_body = bytes("{}", "utf-8")
            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return

        # Live notification starts answer a made-up instance id; updates and ends echo
        # the request's instance id.
        if self.path.startswith("/v1/live_notifications/"):
            body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
            instance_id = body.get("instance_id", LIVE_NOTIFICATION["instance_id"])
            response_body = bytes(json.dumps({"instance_id": instance_id}), "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return

        # Data index updates answer 204 No Content; an item without a name answers 422.
        if self.path.startswith("/v1/data_index/"):
            body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
            items = next(iter(body.values()))
            if any("name" not in item for item in items):
                response_body = bytes(
                    '{"errors":[{"detail":"name is required","status":"422"}]}', "utf-8"
                )
                self.send_response(422)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        response_body = bytes("{}", "utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def do_PUT(self):
        global request_counts

        # Opt-out updates answer 204 No Content; the customer id "missing" answers 404.
        if self.path.endswith("/optouts"):
            content_len = int(self.headers.get("content-length", 0))
            self.rfile.read(content_len)
            if "/customers/missing/" in self.path:
                response_body = bytes('{"meta":{"error":"customer not found"}}', "utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
                return
            self.send_response(204)
            self.end_headers()
            return

        # A collection content replace that doesn't finish in time is queued: 202 Accepted.
        if self.path == "/v1/collections/202/content":
            content_len = int(self.headers.get("content-length", 0))
            self.rfile.read(content_len)
            response_body = bytes(
                '{"collection":{"id":202},"write":{"id":"01JD8X4Q","state":"queued"}}', "utf-8"
            )
            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return

        # Asset and asset folder updates answer 204 No Content.
        if self.path.startswith("/v1/assets/"):
            content_len = int(self.headers.get("content-length", 0))
            self.rfile.read(content_len)
            self.send_response(204)
            self.end_headers()
            return

        # App API updates answer with a JSON body.
        if self.path.startswith("/v1/"):
            content_len = int(self.headers.get("content-length", 0))
            self.rfile.read(content_len)
            response_body = bytes("{}", "utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)
            return

        # extract params
        _id = self.path.split("/")[-1]
        content_len = int(self.headers.get("content-length", 0))
        params = json.loads(self.rfile.read(content_len).decode("utf-8"))
        fail_count = params.get("fail_count", 0)

        # retrieve number of requests already served
        processed = request_counts.get(_id, 0)
        if processed > fail_count:
            # return a valid response
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        # increment number of requests and return invalid response
        request_counts[_id] = processed + 1
        return

    # Silence the server so test output is not cluttered
    def log_message(self, format, *args):
        return


class HTTPSTestCase(unittest.TestCase):
    """Test case class that starts up a https server and exposes it via the `server` attribute.

    The testing server is only created in the setUpClass method so that multiple
    tests can use the same server instance. The server is started in a separate
    thread and once the tests are completed the server is shutdown and cleaned up.
    """

    @classmethod
    def setUpClass(cls):
        # create a server
        cls.server = HTTPServer(("localhost", 0), Handler)
        # create SSL context for Python 3.12+ compatibility
        context = create_ssl_context()
        context.load_cert_chain("./tests/server.pem")
        # upgrade to https
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        # start server instance in new thread
        cls.server_thread = threading.Thread(target=cls.server.serve_forever)
        cls.server_thread.start()
        # Wait a bit for the server to bind to port
        time.sleep(1)

    @classmethod
    def tearDownClass(cls):
        # shutdown server and close thread
        cls.server.shutdown()
        cls.server.socket.close()
        cls.server_thread.join()
