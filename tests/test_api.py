import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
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

    def authorize(self, path): return server.Handler.authorize(self, path)
    def allow_mutation(self, identity, roles): return server.Handler.allow_mutation(self, identity, roles)

    def body(self):
        return self.payload or {}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db_path=Path(self.temp.name)/"test.db"
        server.DB_PATH = self.db_path

    def tearDown(self):
        import gc
        gc.collect()
        self.temp.cleanup()

    def call(self, method, path, payload=None, token=None):
        h = ResponseHarness(path, payload)
        if token: h.headers["Authorization"] = "Bearer " + token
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
        self.assertEqual(status, 401)
        os.environ["OPSFABRIC_ALERTMANAGER_TOKEN"] = "test-token"
        h = ResponseHarness("/api/webhooks/alertmanager", {"alerts": [{"status": "firing", "fingerprint": "am-1", "labels": {"alertname": "HighCPU", "service": "api", "severity": "critical"}, "annotations": {"summary": "CPU high"}}]})
        h.headers["Authorization"] = "Bearer test-token"
        server.Handler.do_POST(h)
        self.assertEqual(h.status, 202)
        self.assertEqual(h.result["received"], 1)
        if previous is None: os.environ.pop("OPSFABRIC_ALERTMANAGER_TOKEN", None)
        else: os.environ["OPSFABRIC_ALERTMANAGER_TOKEN"] = previous

    def test_organization_scoped_alertmanager_token(self):
        _, account=self.call("POST","/api/auth/register",{"organization":"Webhook Org","email":"ops@example.com","password":"another-strong-password"})
        status,integration=self.call("POST","/api/integrations",{"kind":"alertmanager","name":"prod"},account["access_token"])
        self.assertEqual(status,201)
        status,secret=self.call("POST","/api/integrations/"+integration["id"]+"/webhook-token",{},account["access_token"])
        self.assertEqual(status,201)
        h=ResponseHarness("/api/webhooks/alertmanager",{"alerts":[{"status":"firing","fingerprint":"tenant-event","labels":{"alertname":"DiskFull","service":"storage","severity":"critical"},"annotations":{"summary":"Disk nearly full"}}]})
        h.headers["Authorization"]="Bearer "+secret["token"]
        server.Handler.do_POST(h)
        self.assertEqual(h.status,202)
        status,alerts=self.call("GET","/api/alerts",token=account["access_token"])
        self.assertEqual(status,200)
        self.assertEqual(alerts["mode"],"live")
        self.assertEqual(alerts["items"][0]["service"],"storage")
        status, integrations=self.call("GET","/api/integrations",token=account["access_token"])
        self.assertEqual(integrations["items"][0]["status"],"connected")

    def test_incident_comment_is_persisted(self):
        status, incident = self.call("POST", "/api/incidents", {"title": "Test issue", "service": "Test API"})
        self.assertEqual(status, 201)
        status, comment = self.call("POST", "/api/incidents/" + incident["id"] + "/timeline", {"message": "Checking the deployment"})
        self.assertEqual(status, 201)
        self.assertEqual(comment["message"], "Checking the deployment")

    def test_authentication_and_tenant_isolation(self):
        one_status, one = self.call("POST", "/api/auth/register", {"organization":"Northstar A","email":"a@example.com","password":"a-strong-test-password"})
        two_status, two = self.call("POST", "/api/auth/register", {"organization":"Northstar B","email":"b@example.com","password":"b-strong-test-password"})
        self.assertEqual(one_status, 201)
        self.assertEqual(two_status, 201)
        self.assertNotEqual(one["organization"]["id"], two["organization"]["id"])
        self.assertEqual(self.call("POST", "/api/incidents", {"title":"Tenant A","service":"Service A"}, one["access_token"])[0], 201)
        self.assertEqual(self.call("POST", "/api/incidents", {"title":"Tenant B","service":"Service B"}, two["access_token"])[0], 201)
        status, a = self.call("GET", "/api/incidents", token=one["access_token"])
        self.assertEqual(status, 200)
        self.assertTrue(all(i["service"]=="Service A" for i in a["items"]))
        status, b = self.call("GET", "/api/incidents", token=two["access_token"])
        self.assertTrue(all(i["service"]=="Service B" for i in b["items"]))
        login_status, login = self.call("POST", "/api/auth/login", {"email":"a@example.com","password":"a-strong-test-password"})
        self.assertEqual(login_status, 200)
        self.assertEqual(login["organization"]["id"], one["organization"]["id"])
        member_status, member = self.call("POST", "/api/organizations/members", {"email":"viewer@example.com","password":"a-viewer-test-password","role":"viewer"}, login["access_token"])
        self.assertEqual(member_status, 201)
        old = os.environ.get("OPSFABRIC_REQUIRE_AUTH")
        os.environ["OPSFABRIC_REQUIRE_AUTH"] = "1"
        self.assertEqual(self.call("GET", "/api/incidents")[0], 401)
        self.assertEqual(self.call("GET", "/api/incidents", token=login["access_token"])[0], 200)
        viewer_status, viewer = self.call("POST", "/api/auth/login", {"email":"viewer@example.com","password":"a-viewer-test-password","organization_slug":one["organization"]["slug"]})
        self.assertEqual(viewer_status, 200)
        self.assertEqual(self.call("POST", "/api/incidents", {"title":"Denied","service":"API"}, viewer["access_token"])[0], 403)
        if old is None: os.environ.pop("OPSFABRIC_REQUIRE_AUTH", None)
        else: os.environ["OPSFABRIC_REQUIRE_AUTH"] = old

    def test_prometheus_validation_and_live_query(self):
        status, instance = self.call("POST", "/api/integrations", {"kind":"prometheus","name":"dev","endpoint":"http://prometheus.local"})
        self.assertEqual(status, 201)
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return json.dumps({"status":"success","data":{"resultType":"vector","result":[{"metric":{"__name__":"up"},"value":[1,"1"]}]}}).encode()
        with patch("server.urllib.request.urlopen", return_value=FakeResponse()):
            h=ResponseHarness("/api/integrations/"+instance["id"]+"/validate",{})
            h.authorize=server.Handler.authorize.__get__(h)
            h.allow_mutation=server.Handler.allow_mutation.__get__(h)
            server.Handler.do_POST(h)
            self.assertEqual(h.status,200)
            self.assertEqual(h.result["status"],"connected")
            h=ResponseHarness("/api/metrics/query?integration_id="+instance["id"]+"&query=up")
            h.authorize=server.Handler.authorize.__get__(h)
            server.Handler.do_GET(h)
            self.assertEqual(h.status,200)
            self.assertEqual(h.result["mode"],"live")
            status,slo=self.call("POST","/api/slo",{"service":"demo api","target":99.9,"integration_id":instance["id"],"query":"up"})
            self.assertEqual(status,201)
            h=ResponseHarness("/api/slo")
            h.authorize=server.Handler.authorize.__get__(h)
            server.Handler.do_GET(h)
            self.assertEqual(h.result["items"][0]["current"],1.0)
            self.assertEqual(h.result["items"][0]["state"],"breached")

    def test_live_analytics_uses_stored_records_and_labels_gaps(self):
        _,incident=self.call("POST","/api/incidents",{"title":"Observed outage","service":"api"})
        self.call("PATCH","/api/incidents/"+incident["id"],{"status":"Resolved"})
        self.call("POST","/api/alerts",{"name":"api down","service":"api","starts_at":"2026-01-01T00:00:00+00:00"})
        status,data=self.call("GET","/api/analytics")
        self.assertEqual(status,200)
        self.assertEqual(data["mode"],"live")
        self.assertEqual(data["coverage"]["incidents"],1)
        self.assertEqual(data["kpis"][3]["value"],"Not measured")

    def test_copilot_retrieves_only_organization_evidence(self):
        _,one=self.call("POST","/api/auth/register",{"organization":"Copilot A","email":"a@copilot.test","password":"copilot-strong-password"})
        _,two=self.call("POST","/api/auth/register",{"organization":"Copilot B","email":"b@copilot.test","password":"copilot-strong-password"})
        self.call("POST","/api/alerts",{"name":"latency high","service":"checkout","severity":"critical","summary":"p95 exceeds target"},one["access_token"])
        status,a=self.call("POST","/api/copilot",{"question":"why checkout latency"},one["access_token"])
        self.assertEqual(status,200)
        self.assertEqual(a["mode"],"grounded_summary")
        self.assertIn("checkout",a["evidence"][0]["text"])
        status,b=self.call("POST","/api/copilot",{"question":"why checkout latency"},two["access_token"])
        self.assertEqual(status,200)
        self.assertEqual(b["mode"],"no_matching_evidence")


if __name__ == "__main__":
    unittest.main()
