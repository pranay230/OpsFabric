"""OpsFabric local MVP API. Uses only the Python standard library."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import json, os, sqlite3, threading, uuid, urllib.request, urllib.error

ROOT = Path(__file__).parent
DB_PATH = Path(os.environ.get("OPSFABRIC_DB", ROOT / "opsfabric.db"))
LOCK = threading.Lock()
CATALOG = [
    ("prometheus", "Prometheus", "Metrics", "Scrape metrics and query PromQL from your existing Prometheus server.", "◎", "Open source"),
    ("victoriametrics", "VictoriaMetrics", "Metrics", "Connect to a high-performance time-series database.", "◉", "Open source"),
    ("grafana", "Grafana", "Dashboards", "Keep your existing dashboards one click away.", "◫", "Open source"),
    ("alertmanager", "Alertmanager", "Alerting", "Ingest, group and route Prometheus alerts.", "△", "Open source"),
    ("kubernetes", "Kubernetes", "Infrastructure", "Discover clusters, workloads and resource health.", "⎈", "Cloud native"),
    ("slack", "Slack", "Communication", "Send incident updates to the channels your team uses.", "#", "Popular"),
    ("datadog", "Datadog", "Metrics", "Bring Datadog alerts and telemetry into one operational view.", "◌", "Popular"),
    ("aws", "Amazon Web Services", "Infrastructure", "Connect cloud resource inventory and health signals.", "⌁", "Cloud"),
    ("opentelemetry", "OpenTelemetry", "Traces", "Correlate traces and service metadata across your stack.", "⌘", "Open standard"),
    ("pagerduty", "PagerDuty", "Alerting", "Coordinate on-call response with your existing workflow.", "◷", "Popular"),
    ("github", "GitHub Actions", "CI/CD", "See deployment context alongside operational events.", "⌘", "Popular"),
    ("elasticsearch", "Elasticsearch", "Logs", "Keep searchable logs close to incidents and services.", "⌕", "Popular"),
]
DEMO_ALERTS = [
    {"id":"a-101","name":"checkout-api elevated latency","service":"Checkout API","severity":"critical","source":"Prometheus · prod-us-east-1","age":"4 min ago","status":"firing","env":"Production","summary":"p95 latency is 1.8 s, above the 500 ms threshold.","labels":{"cluster":"prod-us-east-1","team":"payments","region":"us-east-1"}},
    {"id":"a-102","name":"payment-worker pod restart loop","service":"Payment Worker","severity":"warning","source":"Alertmanager · prod-us-east-1","age":"9 min ago","status":"firing","env":"Production","summary":"Three restarts detected in the last 10 minutes.","labels":{"namespace":"payments","cluster":"prod-us-east-1"}},
    {"id":"a-103","name":"database connection pool nearing limit","service":"Orders DB","severity":"warning","source":"Prometheus · prod-us-east-1","age":"16 min ago","status":"firing","env":"Production","summary":"Pool is at 87% of configured maximum connections.","labels":{"team":"payments","region":"us-east-1"}},
    {"id":"a-104","name":"node disk pressure","service":"worker-node-07","severity":"info","source":"Kubernetes · staging","age":"28 min ago","status":"acknowledged","env":"Staging","summary":"Ephemeral storage usage has reached 76%.","labels":{"cluster":"staging-eu-west-1","namespace":"batch"}},
    {"id":"a-105","name":"catalog error rate above baseline","service":"Catalog API","severity":"warning","source":"Prometheus · prod-eu-west-1","age":"42 min ago","status":"firing","env":"Production","summary":"5xx responses are above the rolling baseline.","labels":{"team":"commerce","region":"eu-west-1"}},
]
DEMO_INCIDENTS = [
    {"id":"INC-2481","title":"Checkout latency elevated in us-east-1","service":"Checkout API","severity":"critical","status":"Investigating","owner":"Maya Chen","updated":"4 min ago","description":"p95 latency rose after the 14:32 UTC deployment. Database connection pool pressure is also elevated.","timeline":[{"time":"14:36","text":"Incident created from 3 correlated alerts."},{"time":"14:38","text":"Maya Chen assigned as incident commander."}]},
    {"id":"INC-2479","title":"Payment worker restarts","service":"Payment Worker","severity":"high","status":"Mitigating","owner":"Alex Rivera","updated":"18 min ago","description":"Worker pods are restarting in the payments namespace.","timeline":[{"time":"14:22","text":"Alert group promoted to incident."}]},
    {"id":"INC-2475","title":"Catalog API intermittent 5xx errors","service":"Catalog API","severity":"medium","status":"Acknowledged","owner":"Unassigned","updated":"42 min ago","description":"Error rate above baseline in eu-west-1.","timeline":[{"time":"13:58","text":"Incident acknowledged."}]},
]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS integrations (id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, endpoint TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'disconnected', last_sync TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS incidents (id TEXT PRIMARY KEY, title TEXT NOT NULL, service TEXT NOT NULL, severity TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL, description TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.commit()
    return conn

class Handler(BaseHTTPRequestHandler):
    server_version = "OpsFabric/0.1"
    def log_message(self, fmt, *args): print("%s [%s] %s" % (self.log_date_time_string(), self.address_string(), fmt % args))
    def json(self, status, data):
        body = json.dumps(data).encode(); self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.send_header("Access-Control-Allow-Origin","*"); self.end_headers(); self.wfile.write(body)
    def body(self):
        n = int(self.headers.get("Content-Length", "0")); return json.loads(self.rfile.read(n) or b"{}")
    def do_OPTIONS(self):
        self.send_response(204); self.send_header("Access-Control-Allow-Origin","*"); self.send_header("Access-Control-Allow-Methods","GET,POST,PATCH,DELETE,OPTIONS"); self.send_header("Access-Control-Allow-Headers","Content-Type"); self.end_headers()
    def do_GET(self):
        path = urlparse(self.path).path; conn = db()
        if path == "/api/health": return self.json(200,{"status":"ok","product":"OpsFabric","mode":"local-mvp"})
        if path == "/api/catalog": return self.json(200,{"items":[dict(id=i,name=n,category=c,description=d,icon=ic,badge=b) for i,n,c,d,ic,b in CATALOG]})
        if path == "/api/integrations":
            rows = [dict(r) for r in conn.execute("SELECT * FROM integrations ORDER BY created_at DESC")]; return self.json(200,{"items":rows})
        if path == "/api/alerts": return self.json(200,{"items":DEMO_ALERTS,"mode":"demo","notice":"Sample operational data. Connect a source to ingest live alerts."})
        if path == "/api/incidents":
            live = [dict(r) for r in conn.execute("SELECT * FROM incidents ORDER BY created_at DESC")]; return self.json(200,{"items": live + DEMO_INCIDENTS,"mode":"demo" if not live else "mixed"})
        if path == "/api/dashboard":
            integrations = conn.execute("SELECT COUNT(*) n FROM integrations WHERE status='connected'").fetchone()["n"]
            return self.json(200,{"mode":"demo","metrics":{"active_incidents":3,"critical_alerts":1,"availability":"99.94%","slo_compliance":"99.91%","connected_integrations":integrations},"services":[{"name":"Checkout API","team":"Payments","availability":"99.72%","latency":"1.8s","health":"critical","slo":99.95},{"name":"Catalog API","team":"Commerce","availability":"99.96%","latency":"184ms","health":"warning","slo":99.9},{"name":"Identity","team":"Platform","availability":"99.99%","latency":"92ms","health":"healthy","slo":99.9},{"name":"Order Processor","team":"Payments","availability":"99.98%","latency":"246ms","health":"healthy","slo":99.95}],"activity":[{"kind":"incident","title":"Checkout latency elevated","detail":"INC-2481 · Maya Chen assigned","time":"4 min ago"},{"kind":"deploy","title":"checkout-api v2.14.0 deployed","detail":"Production · GitHub Actions","time":"12 min ago"},{"kind":"alert","title":"Payment worker restart loop","detail":"3 pods affected · prod-us-east-1","time":"18 min ago"}],"insight":"Checkout latency increased shortly after the latest deployment. Database connection pool pressure is rising at the same time. Review the deployment and pool saturation before taking action."})
        if path == "/api/topology": return self.json(200,{"mode":"demo","nodes":[{"id":"web","label":"Web App","type":"service","state":"healthy","x":100,"y":180},{"id":"checkout","label":"Checkout API","type":"service","state":"critical","x":330,"y":180},{"id":"worker","label":"Payment Worker","type":"workload","state":"warning","x":560,"y":95},{"id":"db","label":"Orders DB","type":"database","state":"warning","x":560,"y":270},{"id":"gateway","label":"API Gateway","type":"service","state":"healthy","x":100,"y":320}],"edges":[["web","checkout"],["checkout","worker"],["checkout","db"],["gateway","checkout"]]})
        if path == "/api/slo": return self.json(200,{"mode":"demo","items":[{"service":"Checkout API","target":"99.95%","current":"99.72%","budget":"18%","state":"breached"},{"service":"Catalog API","target":"99.90%","current":"99.96%","budget":"72%","state":"healthy"},{"service":"Identity","target":"99.90%","current":"99.99%","budget":"91%","state":"healthy"},{"service":"Order Processor","target":"99.95%","current":"99.98%","budget":"66%","state":"healthy"}]})
        if path == "/api/analytics": return self.json(200,{"mode":"demo","kpis":[{"label":"MTTR","value":"24m","change":"↓ 18%"},{"label":"MTTD","value":"3m 12s","change":"↓ 11%"},{"label":"Alert noise","value":"32%","change":"↓ 8%"},{"label":"Change failure","value":"4.2%","change":"↑ 0.6%"}],"weekly":[22,31,18,28,15,24,12]})
        return self.json(404,{"error":"Not found"})
    def do_POST(self):
        path = urlparse(self.path).path; data = self.body(); conn = db()
        if path == "/api/integrations":
            kind=data.get("kind",""); meta=next((x for x in CATALOG if x[0]==kind),None)
            if not meta: return self.json(400,{"error":"Unknown integration type"})
            name=(data.get("name") or meta[1]).strip(); endpoint=(data.get("endpoint") or "").strip()
            ident=str(uuid.uuid4()); conn.execute("INSERT INTO integrations(id,kind,name,endpoint) VALUES(?,?,?,?)",(ident,kind,name,endpoint)); conn.commit(); row=dict(conn.execute("SELECT * FROM integrations WHERE id=?",(ident,)).fetchone())
            return self.json(201,row)
        if path == "/api/incidents":
            title=data.get("title","").strip(); service=data.get("service","").strip()
            if not title or not service: return self.json(400,{"error":"Title and service are required"})
            ident="INC-"+str(2500+conn.execute("SELECT COUNT(*) n FROM incidents").fetchone()["n"]+1)
            conn.execute("INSERT INTO incidents(id,title,service,severity,status,owner,description) VALUES(?,?,?,?,?,?,?)",(ident,title,service,data.get("severity","medium"),"Investigating",data.get("owner","Unassigned"),data.get("description",""))); conn.commit()
            return self.json(201,{"id":ident,"title":title,"service":service,"severity":data.get("severity","medium"),"status":"Investigating","owner":data.get("owner","Unassigned"),"description":data.get("description","")})
        if path == "/api/copilot":
            q=data.get("question","").strip()
            if not q: return self.json(400,{"error":"Enter a question"})
            return self.json(200,{"mode":"demo","answer":"I can help investigate this using the operational context currently available. The demo workspace shows Checkout API latency at 1.8 s with elevated database connection pool usage after a recent deployment. Check the deployment diff and pool settings first. Connect integrations to ground investigations in live telemetry.","evidence":["Checkout API p95 latency: 1.8 s (demo)","Orders DB connection pool: 87% (demo)","Latest production deployment: 12 min ago (demo)"],"question":q})
        if path.startswith("/api/integrations/") and path.endswith("/validate"):
            ident=path.split("/")[3]; row=conn.execute("SELECT * FROM integrations WHERE id=?",(ident,)).fetchone()
            if not row: return self.json(404,{"error":"Integration not found"})
            endpoint=row["endpoint"].rstrip("/")
            if not endpoint: return self.json(400,{"error":"Configure an API endpoint before testing the connection"})
            if row["kind"] not in ("prometheus","victoriametrics"): return self.json(501,{"error":"Connection validation is only implemented for Prometheus-compatible endpoints in this MVP"})
            try:
                req=urllib.request.Request(endpoint+"/api/v1/query?query=up",headers={"Accept":"application/json","User-Agent":"OpsFabric-local-MVP"})
                with urllib.request.urlopen(req,timeout=5) as res: payload=json.loads(res.read())
                if payload.get("status")!="success": raise ValueError("Prometheus query did not return success")
                conn.execute("UPDATE integrations SET status='connected',last_sync=CURRENT_TIMESTAMP WHERE id=?",(ident,)); conn.commit()
                return self.json(200,{"ok":True,"status":"connected","message":"Prometheus-compatible query succeeded","result_count":len(payload.get("data",{}).get("result",[]))})
            except (urllib.error.URLError,TimeoutError,ValueError,json.JSONDecodeError) as exc:
                conn.execute("UPDATE integrations SET status='error' WHERE id=?",(ident,)); conn.commit()
                return self.json(502,{"ok":False,"status":"error","error":"Connection check failed: "+str(exc)[:240]})
        return self.json(404,{"error":"Not found"})
    def do_PATCH(self):
        path=urlparse(self.path).path.split("/"); conn=db(); data=self.body()
        if len(path)==4 and path[1]=="api" and path[2]=="incidents":
            ident=path[3]; status=data.get("status")
            if status not in ["Triggered","Acknowledged","Investigating","Mitigating","Resolved","Closed"]: return self.json(400,{"error":"Invalid incident status"})
            cur=conn.execute("UPDATE incidents SET status=? WHERE id=?",(status,ident)); conn.commit()
            return self.json(200,{"id":ident,"status":status}) if cur.rowcount else self.json(404,{"error":"Incident not found"})
        return self.json(404,{"error":"Not found"})
    def do_DELETE(self):
        path=urlparse(self.path).path.split("/"); conn=db()
        if len(path)==4 and path[1]=="api" and path[2]=="integrations":
            cur=conn.execute("DELETE FROM integrations WHERE id=?",(path[3],)); conn.commit(); return self.json(200,{"deleted":bool(cur.rowcount)})
        return self.json(404,{"error":"Not found"})

class StaticHandler(Handler):
    def do_GET(self):
        if self.path.startswith("/api/"): return super().do_GET()
        path=(ROOT/"web"/self.path.lstrip("/")).resolve()
        if path.is_dir(): path=ROOT/"web"/"index.html"
        if not path.exists() or ROOT/"web" not in path.parents and path != ROOT/"web"/"index.html": path=ROOT/"web"/"index.html"
        data=path.read_bytes(); self.send_response(200); self.send_header("Content-Type",{ ".html":"text/html; charset=utf-8", ".css":"text/css; charset=utf-8", ".js":"text/javascript; charset=utf-8"}.get(path.suffix,"application/octet-stream")); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)

if __name__ == "__main__":
    host=os.environ.get("OPSFABRIC_HOST","0.0.0.0"); port=int(os.environ.get("PORT","8000")); db()
    print(f"OpsFabric listening on http://{host}:{port}"); ThreadingHTTPServer((host,port),StaticHandler).serve_forever()
