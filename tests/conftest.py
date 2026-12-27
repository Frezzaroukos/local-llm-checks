import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class FakeServer:
    """A chat server on a free local port. A test sets `answer` to decide what it says."""

    def __init__(self):
        self.answer = lambda body: "hello"  # returns text, a message, or an HTTP error code
        self.requests = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append({"path": self.path, "headers": self.headers, "body": body})
                answer = fake.answer(body)
                status, data = 200, {"error": "asked to fail"}
                if isinstance(answer, int):
                    status = answer
                else:
                    message = answer if isinstance(answer, dict) else {"content": answer}
                    finish_reason = message.get("finish_reason", "stop")
                    data = {"choices": [{"message": message, "finish_reason": finish_reason}]}
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"


@pytest.fixture
def server():
    fake = FakeServer()
    threading.Thread(target=fake.http.serve_forever, daemon=True).start()
    yield fake
    fake.http.shutdown()
    fake.http.server_close()
