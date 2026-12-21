import io
import json
import os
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

    def send_response(self, status): self.status = status
    def send_header(self, key, value): pass
    def end_headers(self): pass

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

    def test_onboarding_and_docs_are_served(self):
        h = ResponseHarness("/docs/onboarding.html")
        server.StaticHandler.do_GET(h)
        self.assertEqual(h.status, 200)
        self.assertIn(b"Welcome to OpsFabric", h.wfile.getvalue())
        h = ResponseHarness("/docs/api.md")
        server.StaticHandler.do_GET(h)
        self.assertEqual(h.status, 200)
        self.assertIn(b"Local MVP API", h.wfile.getvalue())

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
        status, _ = self.call("POST", "/api/alerts", {"name": "bad timestamp", "service": "api", "starts_at": "yesterday"})
        self.assertEqual(status, 400)

    def test_alert_deduplication_and_correlation(self):
        alert = {"name": "cpu high", "service": "checkout", "severity": "critical", "labels": {"cluster": "prod"}, "fingerprint": "same-event"}
        status, first = self.call("POST", "/api/alerts", alert)
        self.assertEqual(status, 201)
        status, second = self.call("POST", "/api/alerts", alert)
        self.assertEqual(status, 200)
        self.assertTrue(second["deduplicated"])
        alert.update(name="memory high", fingerprint="second-event")
        status, other = self.call("POST", "/api/alerts", alert)
        self.assertEqual(status, 201)
        status, groups = self.call("GET", "/api/alerts/correlations")
        self.assertEqual(status, 200)
        self.assertEqual(len(groups["items"]), 1)
        self.assertEqual(len(groups["items"][0]["alerts"]), 2)
        status, incident = self.call("POST", "/api/incidents/from-alerts", {"alert_ids": [first["id"], other["id"]]})
        self.assertEqual(status, 201)
        self.assertEqual(incident["alerts_linked"], 2)
        status, timeline = self.call("GET", "/api/incidents/" + incident["id"] + "/timeline")
        self.assertEqual(status, 200)
        self.assertIn("created from 2 alert", timeline["items"][0]["message"])

    def test_slo_topology_and_automation_safety(self):
        status, slo = self.call("POST", "/api/slo", {"service": "checkout", "target": 99.9})
        self.assertEqual(status, 201)
        self.assertEqual(slo["status"], "configured_no_measurements")
        status, node = self.call("POST", "/api/topology/nodes", {"label": "checkout"})
        self.assertEqual(status, 201)
        status, node2 = self.call("POST", "/api/topology/nodes", {"label": "database"})
        self.assertEqual(status, 201)
        status, edge = self.call("POST", "/api/topology/edges", {"source": node["id"], "target": node2["id"]})
        self.assertEqual(status, 201)
        status, workflow = self.call("POST", "/api/workflows", {"name": "restart", "trigger": "pod unavailable", "action": "restart", "target": "checkout"})
        self.assertEqual(status, 201)
        status, error = self.call("POST", "/api/workflows/" + workflow["id"] + "/runs", {})
        self.assertEqual(status, 409)
        h = ResponseHarness("/api/workflows/" + workflow["id"], {"enabled": True})
        h.command = "PATCH"
        server.Handler.do_PATCH(h)
        self.assertEqual(h.status, 200)
        status, run = self.call("POST", "/api/workflows/" + workflow["id"] + "/runs", {})
        self.assertEqual(status, 202)
        self.assertFalse(run["executed"])
        self.assertIn("No action was executed", run["message"])

    def test_alertmanager_webhook_requires_token_and_ingests(self):
        previous = os.environ.get("OPSFABRIC_ALERTMANAGER_TOKEN")
        os.environ.pop("OPSFABRIC_ALERTMANAGER_TOKEN", None)
        status, data = self.call("POST", "/api/webhooks/alertmanager", {"alerts": []})
        self.assertEqual(status, 503)
        os.environ["OPSFABRIC_ALERTMANAGER_TOKEN"] = "test-token"
        h = ResponseHarness("/api/webhooks/alertmanager", {"alerts": [{"status": "firing", "fingerprint": "am-1", "labels": {"alertname": "HighCPU", "service": "api", "severity": "critical"}, "annotations": {"summary": "CPU high"}}]})
        h.headers["Authorization"] = "Bearer test-token"
        server.Handler.do_POST(h)
        self.assertEqual(h.status, 202)
        self.assertEqual(h.result["received"], 1)
        if previous is None: os.environ.pop("OPSFABRIC_ALERTMANAGER_TOKEN", None)
        else: os.environ["OPSFABRIC_ALERTMANAGER_TOKEN"] = previous

    def test_incident_comment_is_persisted(self):
        status, incident = self.call("POST", "/api/incidents", {"title": "Test issue", "service": "Test API"})
        self.assertEqual(status, 201)
        status, comment = self.call("POST", "/api/incidents/" + incident["id"] + "/timeline", {"message": "Checking the deployment"})
        self.assertEqual(status, 201)
        self.assertEqual(comment["message"], "Checking the deployment")


if __name__ == "__main__":
    unittest.main()
