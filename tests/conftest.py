import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import anthropic
import httpx
import pytest

from biomed_data_scout.http import Http


@pytest.fixture
def fake_http():
    """Http that answers with fn(request) -> dict | httpx.Response and never touches the network."""

    def make(fn, **kw):
        def handler(request):
            out = fn(request)
            return out if isinstance(out, httpx.Response) else httpx.Response(200, json=out)

        return Http(transport=httpx.MockTransport(handler), **kw)

    return make


@pytest.fixture
def fake_claude():
    """A local Messages API that returns the given replies in order. Returns (client, received requests)."""
    servers = []

    def make(replies):
        queue, requests = list(replies), []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                requests.append(body)
                reply = queue.pop(0)
                content, stop = reply(body) if callable(reply) else reply
                data = json.dumps(
                    {
                        "id": f"msg_{len(requests)}", "type": "message", "role": "assistant", "model": "test",
                        "content": content, "stop_reason": stop, "stop_sequence": None,
                        "usage": {"input_tokens": 10, "output_tokens": 5},
                    }
                ).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        server = HTTPServer(("127.0.0.1", 0), Handler)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        client = anthropic.Anthropic(
            api_key="test", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=0,
            http_client=anthropic.DefaultHttpxClient(trust_env=False),
        )
        return client, requests

    yield make
    for s in servers:
        s.shutdown()


@pytest.fixture
def cfg():
    from biomed_data_scout.config import Config

    return Config.model_validate(
        {
            "categories": {"ecg": {"name": "ECG", "queries": ["ECG"], "keywords": ["ecg"], "exclude": ["canine"]}},
            "sources": ["physionet"],
        }
    )
