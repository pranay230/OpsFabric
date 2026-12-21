import io
import json
import tempfile
import unittest
from pathlib import Path

import server


class ResponseHarness:
    """Invoke API handlers in process, avoiding network/socket dependencies."""
    def __init__(self, path, body=None):
        self.path = path
        self.command = "POST" if body is not None else "GET"
        self.headers = {"Content-Length": str(len(json.dumps(body).encode()) if body is not None else 0)}
        self.rfile = io.BytesIO(json.dumps(body).encode() if body is not None else b"")
        self.wfile = io.BytesIO()
        self.payload = body
        self.status = None

    def json(self, status, data):
        self.status, self.result = status, data

    def body(self):
        return self.payload or {}


class ApiTests(unittest.TestCase):
    def setUp(self):
        handle, name = tempfile.mkstemp(suffix=".db")
        import os
        os.close(handle)
        self.db_path = Path(name)
        server.DB_PATH = self.db_path

    def tearDown(self):
        import gc, os
        gc.collect()
        try: os.unlink(self.db_path)
        except PermissionError: pass

    def call(self, method, path, payload=None):
        h = ResponseHarness(path, payload)
        if method == "GET": server.Handler.do_GET(h)
        elif method == "POST": server.Handler.do_POST(h)
        elif method == "PATCH": server.Handler.do_PATCH(h)
        return h.status, getattr(h, "result", None)

    def test_health_and_catalog(self):
        status, data = self.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        status, data = self.call("GET", "/api/catalog")
        self.assertEqual(status, 200)
        self.assertIn("prometheus", [item["id"] for item in data["items"]])

    def test_incident_lifecycle(self):
        status, data = self.call("POST", "/api/incidents", {"title": "Test issue", "service": "Test API"})
        self.assertEqual(status, 201)
        self.assertEqual(data["status"], "Investigating")
        h = ResponseHarness("/api/incidents/" + data["id"], {"status": "Mitigating"})
        h.command = "PATCH"
        server.Handler.do_PATCH(h)
        self.assertEqual(h.status, 200)
        self.assertEqual(h.result["status"], "Mitigating")

    def test_invalid_incident_rejected(self):
        status, _ = self.call("POST", "/api/incidents", {"title": "Missing service"})
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
