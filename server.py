"""OpsFabric local MVP API. Uses only the Python standard library."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlsplit, urlencode
import json, os, sqlite3, threading, uuid, urllib.request, urllib.error, secrets, re
from datetime import datetime, timezone
import hashlib, hmac, math
from ai import generate as generate_copilot, rank_evidence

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

def db(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS integrations (id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, endpoint TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'disconnected', last_sync TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS incidents (id TEXT PRIMARY KEY, title TEXT NOT NULL, service TEXT NOT NULL, severity TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL, description TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS alerts (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, name TEXT NOT NULL, service TEXT NOT NULL, severity TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, summary TEXT NOT NULL, labels TEXT NOT NULL, starts_at TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS incident_timeline (id TEXT PRIMARY KEY, incident_id TEXT NOT NULL, kind TEXT NOT NULL, actor TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS topology_nodes (id TEXT PRIMARY KEY, label TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'unknown', metadata TEXT NOT NULL DEFAULT '{}')")
    conn.execute("CREATE TABLE IF NOT EXISTS topology_edges (source TEXT NOT NULL, target TEXT NOT NULL, relationship TEXT NOT NULL DEFAULT 'depends_on', PRIMARY KEY(source,target))")
    conn.execute("CREATE TABLE IF NOT EXISTS slos (id TEXT PRIMARY KEY, service TEXT NOT NULL, name TEXT NOT NULL, objective REAL NOT NULL, window_days INTEGER NOT NULL, metric TEXT NOT NULL, target REAL NOT NULL, integration_id TEXT NOT NULL DEFAULT '', query TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    for column,definition in (("integration_id","TEXT NOT NULL DEFAULT ''"),("query","TEXT NOT NULL DEFAULT ''")):
        try: conn.execute("ALTER TABLE slos ADD COLUMN "+column+" "+definition)
        except sqlite3.OperationalError: pass
    conn.execute("CREATE TABLE IF NOT EXISTS workflows (id TEXT PRIMARY KEY, name TEXT NOT NULL, trigger TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, requires_approval INTEGER NOT NULL DEFAULT 1, enabled INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS workflow_runs (id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, status TEXT NOT NULL, requested_by TEXT NOT NULL, approved_by TEXT, result TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS audit_events (id TEXT PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.commit()
    return conn

def identity_db():
    conn=sqlite3.connect(DB_PATH); conn.row_factory=sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS organizations(id TEXT PRIMARY KEY, name TEXT NOT NULL, slug TEXT NOT NULL UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, email TEXT NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL, role TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(organization_id,email))")
    conn.execute("CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, organization_id TEXT NOT NULL, expires_at TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS webhook_tokens(token_hash TEXT PRIMARY KEY, organization_id TEXT NOT NULL, integration_id TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.commit(); return conn

def tenant_db(organization_id=None):
    if not organization_id: return db()
    tenant_dir=DB_PATH.parent/"tenants"; tenant_dir.mkdir(parents=True,exist_ok=True)
    path=tenant_dir/(organization_id+".db")
    return db(path)

def request_identity(handler):
    auth=handler.headers.get("Authorization","")
    if not auth.startswith("Bearer "): return None
    token=auth[7:]
    conn=identity_db()
    try:
        row=conn.execute("SELECT u.id,u.email,u.role,u.organization_id,o.name AS organization_name,o.slug FROM sessions s JOIN users u ON u.id=s.user_id JOIN organizations o ON o.id=s.organization_id WHERE s.token_hash=? AND s.expires_at>?",(hashlib.sha256(token.encode()).hexdigest(),datetime.now(timezone.utc).isoformat())).fetchone()
        return dict(row) if row else None
    finally: conn.close()

def auth_required(): return os.environ.get("OPSFABRIC_REQUIRE_AUTH","0").lower() in ("1","true","yes")

def require_role(identity, roles): return identity is None or identity.get("role") in roles

def create_session(conn,user):
    token=secrets.token_urlsafe(36); expires=(datetime.now(timezone.utc)+__import__('datetime').timedelta(hours=12)).isoformat()
    conn.execute("INSERT INTO sessions(token_hash,user_id,organization_id,expires_at) VALUES(?,?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),user["id"],user["organization_id"],expires)); conn.commit()
    return token,expires

def audit(conn, action, resource, details, actor="local-user"):
    conn.execute("INSERT INTO audit_events(id,actor,action,resource,details) VALUES(?,?,?,?,?)",(str(uuid.uuid4()),actor,action,resource,json.dumps(details)))

def parse_time(value):
    result=datetime.fromisoformat(str(value).replace("Z","+00:00"))
    return result.replace(tzinfo=timezone.utc) if result.tzinfo is None else result

def correlate_alerts(conn, seconds=300):
    rows=conn.execute("SELECT * FROM alerts WHERE status='firing' ORDER BY starts_at DESC").fetchall()
    groups=[]
    for alert in rows:
        labels=json.loads(alert["labels"]); match=None
        for group in groups:
            common=set(labels).intersection(group["labels"])
            same_service=alert["service"]==group["service"]
            near=abs((parse_time(alert["starts_at"])-parse_time(group["starts_at"])).total_seconds()) <= seconds
            if near and (same_service or any(labels[k]==group["labels"][k] for k in common)):
                match=group; break
        if match:
            match["alerts"].append(dict(alert)); match["reasons"].append("Shared service or label within the correlation time window")
        else: groups.append({"service":alert["service"],"labels":labels,"starts_at":alert["starts_at"],"alerts":[dict(alert)],"reasons":[]})
    return [{"service":g["service"],"alerts":[{**a,"labels":json.loads(a["labels"])} for a in g["alerts"]],"explanation":("Signals share service/labels and arrived within five minutes." if len(g["alerts"])>1 else "No related alert met the current correlation rules."),"rules":["five-minute time window","common service or label"]} for g in groups]

class Handler(BaseHTTPRequestHandler):
    server_version = "OpsFabric/0.1"
    def log_message(self, fmt, *args): print("%s [%s] %s" % (self.log_date_time_string(), self.address_string(), fmt % args))
    def json(self, status, data):
        body = json.dumps(data).encode(); self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def body(self):
        n = int(self.headers.get("Content-Length", "0")); return json.loads(self.rfile.read(n) or b"{}")
    def authorize(self,path):
        if path.startswith("/api/auth/") or path in ("/api/health","/api/catalog","/api/webhooks/alertmanager"): return None,False
        raw=self.headers.get("Authorization",""); identity=request_identity(self) if raw.startswith("Bearer ") else None
        if raw.startswith("Bearer ") and identity is None: self.json(401,{"error":"Invalid or expired session"}); return None,True
        if auth_required() and identity is None: self.json(401,{"error":"Authentication required"}); return None,True
        self.identity=identity
        return identity,False
    def allow_mutation(self,identity,roles):
        if require_role(identity,roles): return True
        self.json(403,{"error":"Your organization role does not permit this operation"}); return False
    def do_OPTIONS(self):
        self.send_response(204); self.end_headers()
    def do_GET(self):
        path = urlparse(self.path).path
        if path=="/api/auth/me":
            identity=request_identity(self)
            return self.json(200,{"user":{"id":identity["id"],"email":identity["email"],"role":identity["role"]},"organization":{"id":identity["organization_id"],"name":identity["organization_name"],"slug":identity["slug"]}}) if identity else self.json(401,{"error":"Login required"})
        identity,blocked=self.authorize(path)
        if blocked: return
        conn=tenant_db(identity["organization_id"] if identity else None)
        if path=="/api/organizations/current" and identity: return self.json(200,{"organization":{"id":identity["organization_id"],"name":identity["organization_name"],"slug":identity["slug"]},"user":{"id":identity["id"],"email":identity["email"],"role":identity["role"]}})
        if path=="/api/organizations/members" and identity:
            central=identity_db(); users=[dict(r) for r in central.execute("SELECT id,email,role,created_at FROM users WHERE organization_id=? ORDER BY created_at",(identity["organization_id"],))]; central.close(); return self.json(200,{"items":users})
        if path == "/api/health": return self.json(200,{"status":"ok","product":"OpsFabric","mode":"local-mvp"})
        if path == "/api/catalog": return self.json(200,{"items":[dict(id=i,name=n,category=c,description=d,icon=ic,badge=b) for i,n,c,d,ic,b in CATALOG]})
        if path == "/api/integrations":
            rows = [dict(r) for r in conn.execute("SELECT * FROM integrations ORDER BY created_at DESC")]; return self.json(200,{"items":rows})
        if path == "/api/metrics/query":
            params=parse_qs(urlparse(self.path).query); ident=(params.get("integration_id") or [""])[0]; query=(params.get("query") or [""])[0]
            if not query or len(query)>1000: return self.json(400,{"error":"A PromQL query of 1000 characters or fewer is required"})
            integration=conn.execute("SELECT * FROM integrations WHERE id=?",(ident,)).fetchone()
            if not integration: return self.json(404,{"error":"Integration not found"})
            if integration["kind"] not in ("prometheus","victoriametrics") or integration["status"]!="connected": return self.json(409,{"error":"A validated Prometheus-compatible integration is required"})
            endpoint=integration["endpoint"].rstrip("/"); parsed=urlsplit(endpoint)
            if parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password: return self.json(400,{"error":"Invalid integration endpoint"})
            try:
                req=urllib.request.Request(endpoint+"/api/v1/query?"+urlencode({"query":query}),headers={"Accept":"application/json","User-Agent":"OpsFabric-local-MVP"})
                with urllib.request.urlopen(req,timeout=10) as res: payload=json.loads(res.read())
                if payload.get("status")!="success": return self.json(502,{"error":payload.get("error","Prometheus query failed")})
                return self.json(200,{"mode":"live","integration_id":ident,"query":query,"data":payload.get("data",{}),"fetched_at":datetime.now(timezone.utc).isoformat()})
            except (urllib.error.URLError,TimeoutError,json.JSONDecodeError) as exc: return self.json(502,{"error":"Prometheus query failed: "+str(exc)[:200]})
        if path == "/api/alerts":
            live=[dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY starts_at DESC")]
            for a in live: a["labels"]=json.loads(a["labels"])
            return self.json(200,{"items":live or DEMO_ALERTS,"mode":"live" if live else "demo","notice":None if live else "Sample operational data. Ingest alerts to see live signals."})
        if path == "/api/alerts/correlations":
            groups=correlate_alerts(conn)
            return self.json(200,{"items":groups,"mode":"live" if conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] else "demo"})
        if path == "/api/incidents":
            live = [dict(r) for r in conn.execute("SELECT * FROM incidents ORDER BY created_at DESC")]
            for i in live: i["timeline"]=[dict(t) for t in conn.execute("SELECT * FROM incident_timeline WHERE incident_id=? ORDER BY created_at",(i["id"],))]
            return self.json(200,{"items": live + (DEMO_INCIDENTS if not live else []),"mode":"demo" if not live else "live"})
        if path.startswith("/api/incidents/") and path.endswith("/timeline"):
            ident=path.split("/")[3]; events=[dict(r) for r in conn.execute("SELECT * FROM incident_timeline WHERE incident_id=? ORDER BY created_at",(ident,))]
            return self.json(200,{"items":events,"mode":"live"})
        if path.startswith("/api/incidents/") and path.endswith("/rca"):
            ident=path.split("/")[3]; incident=conn.execute("SELECT * FROM incidents WHERE id=?",(ident,)).fetchone()
            if not incident: return self.json(404,{"error":"RCA is available for locally stored incidents only"})
            evidence=[dict(r) for r in conn.execute("SELECT id,name,severity,source,status,summary,labels,starts_at FROM alerts WHERE service=? ORDER BY starts_at DESC LIMIT 20",(incident["service"],))]
            for item in evidence: item["labels"]=json.loads(item["labels"])
            timeline=[dict(r) for r in conn.execute("SELECT kind,message,created_at FROM incident_timeline WHERE incident_id=? ORDER BY created_at",(ident,))]
            return self.json(200,{"incident":dict(incident),"evidence":evidence,"timeline":timeline,"mode":"live" if evidence else "insufficient_evidence","hypothesis":("Related alerts show a concurrent service signal. This establishes correlation only, not causality." if evidence else "No live telemetry evidence is linked to this incident; no root-cause hypothesis is available."),"confidence":"low" if evidence else "none"})
        if path == "/api/dashboard":
            integrations = conn.execute("SELECT COUNT(*) n FROM integrations WHERE status='connected'").fetchone()["n"]
            return self.json(200,{"mode":"demo","metrics":{"active_incidents":3,"critical_alerts":1,"availability":"99.94%","slo_compliance":"99.91%","connected_integrations":integrations},"services":[{"name":"Checkout API","team":"Payments","availability":"99.72%","latency":"1.8s","health":"critical","slo":99.95},{"name":"Catalog API","team":"Commerce","availability":"99.96%","latency":"184ms","health":"warning","slo":99.9},{"name":"Identity","team":"Platform","availability":"99.99%","latency":"92ms","health":"healthy","slo":99.9},{"name":"Order Processor","team":"Payments","availability":"99.98%","latency":"246ms","health":"healthy","slo":99.95}],"activity":[{"kind":"incident","title":"Checkout latency elevated","detail":"INC-2481 · Maya Chen assigned","time":"4 min ago"},{"kind":"deploy","title":"checkout-api v2.14.0 deployed","detail":"Production · GitHub Actions","time":"12 min ago"},{"kind":"alert","title":"Payment worker restart loop","detail":"3 pods affected · prod-us-east-1","time":"18 min ago"}],"insight":"Checkout latency increased shortly after the latest deployment. Database connection pool pressure is rising at the same time. Review the deployment and pool saturation before taking action."})
        if path == "/api/topology":
            nodes=[dict(r) for r in conn.execute("SELECT * FROM topology_nodes")]
            if nodes:
                for i,n in enumerate(nodes):
                    n["metadata"]=json.loads(n["metadata"]); n["type"]=n.pop("kind"); n["x"]=90+(i%3)*225; n["y"]=75+(i//3)*120
                return self.json(200,{"mode":"live","nodes":nodes,"edges":[[r[0],r[1]] for r in conn.execute("SELECT source,target FROM topology_edges")]})
            return self.json(200,{"mode":"demo","nodes":[{"id":"web","label":"Web App","type":"service","state":"healthy","x":100,"y":180},{"id":"checkout","label":"Checkout API","type":"service","state":"critical","x":330,"y":180},{"id":"worker","label":"Payment Worker","type":"workload","state":"warning","x":560,"y":95},{"id":"db","label":"Orders DB","type":"database","state":"warning","x":560,"y":270},{"id":"gateway","label":"API Gateway","type":"service","state":"healthy","x":100,"y":320}],"edges":[["web","checkout"],["checkout","worker"],["checkout","db"],["gateway","checkout"]]})
        if path == "/api/slo":
            items=[dict(r) for r in conn.execute("SELECT * FROM slos ORDER BY service")]
            if items:
                for x in items:
                    target=float(x["target"]); x["current"]="No measurement"; x["budget"]="Not measured"; x["state"]="no_measurements"; x["measurement_error"]=None
                    if x["query"] and x["integration_id"]:
                        integration=conn.execute("SELECT * FROM integrations WHERE id=? AND status='connected'",(x["integration_id"],)).fetchone()
                        if integration:
                            try:
                                req=urllib.request.Request(integration["endpoint"].rstrip("/")+"/api/v1/query?"+urlencode({"query":x["query"]}),headers={"Accept":"application/json","User-Agent":"OpsFabric-local-MVP"})
                                with urllib.request.urlopen(req,timeout=8) as response: payload=json.loads(response.read())
                                values=payload.get("data",{}).get("result",[])
                                if payload.get("status")=="success" and values:
                                    measured=float(values[0].get("value",[None,None])[1])
                                    if not math.isfinite(measured): raise ValueError("Prometheus result is not a finite number")
                                    x["current"]=round(measured,4)
                                    if x["metric"]=="availability":
                                        consumed=min(100,max(0,((target-measured)/max(0.000001,100-target))*100)); x["budget"]=str(round(100-consumed,1))+"%"; x["state"]="healthy" if measured>=target else "breached"
                                    else: x["budget"]="Not calculable"; x["state"]="healthy" if measured<=target else "breached"
                                elif payload.get("status")!="success": raise ValueError(payload.get("error","Prometheus query failed"))
                                else: x["current"]="No series"; x["state"]="no_data"
                            except (urllib.error.URLError,TimeoutError,ValueError,json.JSONDecodeError,TypeError) as exc: x["state"]="query_error"; x["measurement_error"]=str(exc)[:180]
                        else: x["state"]="integration_unavailable"
                    x["target"]=str(target)+("%" if x["metric"]=="availability" else " ms")
                return self.json(200,{"mode":"live","items":items})
            return self.json(200,{"mode":"demo","items":[{"service":"Checkout API","target":"99.95%","current":"99.72%","budget":"18%","state":"breached"},{"service":"Catalog API","target":"99.90%","current":"99.96%","budget":"72%","state":"healthy"},{"service":"Identity","target":"99.90%","current":"99.99%","budget":"91%","state":"healthy"},{"service":"Order Processor","target":"99.95%","current":"99.98%","budget":"66%","state":"healthy"}]})
        if path == "/api/workflows": return self.json(200,{"items":[dict(r) for r in conn.execute("SELECT * FROM workflows ORDER BY created_at DESC")],"runs":[dict(r) for r in conn.execute("SELECT * FROM workflow_runs ORDER BY created_at DESC LIMIT 50")],"mode":"live"})
        if path == "/api/audit": return self.json(200,{"items":[dict(r) for r in conn.execute("SELECT * FROM audit_events ORDER BY created_at DESC LIMIT 100")],"mode":"live"})
        if path == "/api/analytics":
            total=conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]; alert_count=conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            if total or alert_count:
                durations=[]
                for incident in conn.execute("SELECT * FROM incidents WHERE status IN ('Resolved','Closed')"):
                    resolved=conn.execute("SELECT created_at FROM incident_timeline WHERE incident_id=? AND message LIKE 'Status changed to Resolved%' ORDER BY created_at LIMIT 1",(incident["id"],)).fetchone()
                    if resolved:
                        minutes=(parse_time(resolved["created_at"])-parse_time(incident["created_at"])).total_seconds()/60
                        if minutes>=0: durations.append(minutes)
                delays=[]
                for alert in conn.execute("SELECT starts_at,created_at FROM alerts"):
                    mins=(parse_time(alert["created_at"])-parse_time(alert["starts_at"])).total_seconds()/60
                    if mins>=0: delays.append(mins)
                firing_count=conn.execute("SELECT COUNT(*) FROM alerts WHERE status='firing'").fetchone()[0]; groups=len(correlate_alerts(conn)); noise=round(100*(1-groups/max(1,firing_count))) if firing_count else None
                avg_mttr=round(sum(durations)/len(durations)) if durations else None; avg_mttd=round(sum(delays)/len(delays),1) if delays else None
                return self.json(200,{"mode":"live","kpis":[{"label":"MTTR","value":str(avg_mttr)+"m" if avg_mttr is not None else "No data","change":"computed from resolved incidents"},{"label":"MTTD","value":str(avg_mttd)+"m" if avg_mttd is not None else "No data","change":"ingestion minus source time"},{"label":"Alert noise","value":str(noise)+"%" if noise is not None else "No data","change":"estimated from firing alert groups"},{"label":"Change failure","value":"Not measured","change":"deployment source not configured"}],"weekly":[],"coverage":{"incidents":total,"alerts":alert_count,"firing_alerts":firing_count,"resolved_incidents":len(durations)},"definitions":{"mttr":"mean created-to-resolved duration for stored incidents","mttd":"mean source-to-ingestion delay for stored alerts","alert_noise":"one minus current firing group count divided by firing alert count; approximate"}})
            return self.json(200,{"mode":"demo","kpis":[{"label":"MTTR","value":"24m","change":"↓ 18%"},{"label":"MTTD","value":"3m 12s","change":"↓ 11%"},{"label":"Alert noise","value":"32%","change":"↓ 8%"},{"label":"Change failure","value":"4.2%","change":"↑ 0.6%"}],"weekly":[22,31,18,28,15,24,12]})
        return self.json(404,{"error":"Not found"})
    def do_POST(self):
        path = urlparse(self.path).path; data = self.body()
        if path=="/api/auth/register":
            if os.environ.get("OPSFABRIC_ALLOW_SIGNUP","1").lower() in ("0","false","no"): return self.json(403,{"error":"Organization self-registration is disabled"})
            org=str(data.get("organization","")).strip(); email=str(data.get("email","")).strip().lower(); password=data.get("password","")
            if not org or len(org)>120 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or not isinstance(password,str) or len(password)<12: return self.json(400,{"error":"Provide an organization, valid email and password of at least 12 characters"})
            slug=re.sub(r"[^a-z0-9]+","-",org.lower()).strip("-")[:64] or "org"; central=identity_db(); orgid=str(uuid.uuid4()); uid=str(uuid.uuid4()); salt=secrets.token_bytes(16); hashed=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32)
            try:
                central.execute("INSERT INTO organizations(id,name,slug) VALUES(?,?,?)",(orgid,org,slug)); central.execute("INSERT INTO users(id,organization_id,email,salt,password_hash,role) VALUES(?,?,?,?,?,?)",(uid,orgid,email,salt,hashed,"admin")); token,expires=create_session(central,{"id":uid,"organization_id":orgid}); central.close()
            except sqlite3.IntegrityError:
                central.close(); return self.json(409,{"error":"Organization slug or organization user already exists"})
            tenant_db(orgid).close()
            return self.json(201,{"access_token":token,"token_type":"Bearer","expires_at":expires,"user":{"id":uid,"email":email,"role":"admin"},"organization":{"id":orgid,"name":org,"slug":slug}})
        if path=="/api/auth/login":
            email=str(data.get("email","")).strip().lower(); password=data.get("password",""); slug=data.get("organization_slug"); central=identity_db()
            rows=central.execute("SELECT u.*,o.name AS organization_name,o.slug FROM users u JOIN organizations o ON o.id=u.organization_id WHERE u.email=?"+(" AND o.slug=?" if slug else ""),(email,slug) if slug else (email,)).fetchall()
            if not rows: central.close(); return self.json(401,{"error":"Invalid email or password"})
            if len(rows)>1: central.close(); return self.json(400,{"error":"Organization slug is required for this email"})
            user=rows[0]; valid=hashlib.scrypt(str(password).encode(),salt=user["salt"],n=2**14,r=8,p=1,dklen=32)
            if not hmac.compare_digest(valid,user["password_hash"]): central.close(); return self.json(401,{"error":"Invalid email or password"})
            token,expires=create_session(central,user); central.close()
            return self.json(200,{"access_token":token,"token_type":"Bearer","expires_at":expires,"user":{"id":user["id"],"email":email,"role":user["role"]},"organization":{"id":user["organization_id"],"name":user["organization_name"],"slug":user["slug"]}})
        if path=="/api/auth/logout":
            identity=request_identity(self)
            if not identity: return self.json(401,{"error":"Login required"})
            central=identity_db(); token=self.headers.get("Authorization","")[7:]; central.execute("DELETE FROM sessions WHERE token_hash=?",(hashlib.sha256(token.encode()).hexdigest(),)); central.commit(); central.close(); return self.json(200,{"logged_out":True})
        identity,blocked=self.authorize(path)
        if blocked: return
        required=("admin",) if path.startswith(("/api/integrations","/api/topology","/api/slo","/api/workflows","/api/workflow-runs","/api/organizations")) else (("admin","responder","viewer") if path=="/api/copilot" else ("admin","responder"))
        if not self.allow_mutation(identity,required): return
        tenant_id=identity["organization_id"] if identity else None; webhook_ok=False; webhook_integration_id=None
        if path.startswith("/api/integrations/") and path.endswith("/webhook-token"):
            if not identity: return self.json(401,{"error":"Sign in to an organization before issuing a webhook token"})
            parts=path.split("/"); instance_id=parts[3]; integration=tenant_db(tenant_id).execute("SELECT * FROM integrations WHERE id=?",(instance_id,)).fetchone()
            if not integration: return self.json(404,{"error":"Integration not found"})
            if integration["kind"]!="alertmanager": return self.json(400,{"error":"Webhook tokens are supported for Alertmanager instances"})
            raw=secrets.token_urlsafe(36); central=identity_db(); central.execute("DELETE FROM webhook_tokens WHERE organization_id=? AND integration_id=?",(tenant_id,instance_id)); central.execute("INSERT INTO webhook_tokens(token_hash,organization_id,integration_id) VALUES(?,?,?)",(hashlib.sha256(raw.encode()).hexdigest(),tenant_id,instance_id)); central.commit(); central.close(); scoped=tenant_db(tenant_id); audit(scoped,"integration.webhook_token.rotate",instance_id,{}); scoped.commit(); scoped.close(); return self.json(201,{"token":raw,"header":"Authorization: Bearer <token>","delivery_url":"/api/webhooks/alertmanager","shown_once":True})
        if path=="/api/webhooks/alertmanager":
            auth=self.headers.get("Authorization",""); bearer=auth[7:] if auth.startswith("Bearer ") else ""; central=identity_db()
            row=central.execute("SELECT organization_id,integration_id FROM webhook_tokens WHERE token_hash=?",(hashlib.sha256(bearer.encode()).hexdigest(),)).fetchone() if bearer else None
            global_token=os.environ.get("OPSFABRIC_ALERTMANAGER_TOKEN")
            if row: tenant_id=row["organization_id"]; webhook_integration_id=row["integration_id"]; webhook_ok=True
            elif global_token and hmac.compare_digest(auth,"Bearer "+global_token): webhook_ok=True
            else: central.close(); return self.json(401,{"error":"Invalid webhook token"})
            central.close()
        conn=tenant_db(tenant_id)
        if path=="/api/organizations/members":
            email=str(data.get("email","")).strip().lower(); password=data.get("password",""); role=data.get("role","responder")
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or not isinstance(password,str) or len(password)<12 or role not in ("admin","responder","viewer"): return self.json(400,{"error":"Provide a valid email, 12-character password and admin/responder/viewer role"})
            salt=secrets.token_bytes(16); hashed=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32); uid=str(uuid.uuid4()); central=identity_db()
            try: central.execute("INSERT INTO users(id,organization_id,email,salt,password_hash,role) VALUES(?,?,?,?,?,?)",(uid,identity["organization_id"],email,salt,hashed,role)); central.commit()
            except sqlite3.IntegrityError: central.close(); return self.json(409,{"error":"Email is already a member of this organization"})
            central.close(); audit(conn,"organization.member.add",uid,{"role":role,"email":email}); conn.commit(); return self.json(201,{"id":uid,"email":email,"role":role})
        if path == "/api/alerts":
            name=str(data.get("name","")).strip(); service=str(data.get("service","")).strip()
            if not name or not service: return self.json(400,{"error":"Alert name and service are required"})
            severity=data.get("severity","warning")
            if severity not in ("critical","high","warning","medium","info","low"): return self.json(400,{"error":"Unsupported severity"})
            labels=data.get("labels",{})
            if not isinstance(labels,dict): return self.json(400,{"error":"Alert labels must be an object"})
            fingerprint=data.get("fingerprint") or hashlib.sha256((name+service+json.dumps(labels,sort_keys=True)).encode()).hexdigest()
            now=data.get("starts_at") or datetime.now(timezone.utc).isoformat()
            try: parse_time(now)
            except ValueError: return self.json(400,{"error":"starts_at must be an ISO 8601 timestamp"})
            existing=conn.execute("SELECT id FROM alerts WHERE fingerprint=? AND status='firing'",(fingerprint,)).fetchone()
            if existing: return self.json(200,{"id":existing["id"],"deduplicated":True,"fingerprint":fingerprint})
            ident="ALT-"+uuid.uuid4().hex[:10].upper(); conn.execute("INSERT INTO alerts(id,fingerprint,name,service,severity,source,status,summary,labels,starts_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(ident,fingerprint,name,service,severity,str(data.get("source","API")),"firing",str(data.get("summary","")),json.dumps(labels),now)); audit(conn,"alert.ingest",ident,{"source":data.get("source","API")}); conn.commit()
            return self.json(201,{"id":ident,"fingerprint":fingerprint,"deduplicated":False,"mode":"live"})
        if path == "/api/webhooks/alertmanager":
            if not webhook_ok: return self.json(401,{"error":"Invalid webhook token"})
            items=[]
            for item in data.get("alerts",[]):
                labels=item.get("labels",{}); name=labels.get("alertname","Alertmanager alert"); service=labels.get("service",labels.get("app",labels.get("job","unknown service")))
                severity=labels.get("severity","warning").lower(); severity=severity if severity in ("critical","high","warning","medium","info","low") else "warning"
                if not isinstance(labels,dict): continue
                starts=item.get("startsAt") or datetime.now(timezone.utc).isoformat()
                try: parse_time(starts)
                except ValueError: starts=datetime.now(timezone.utc).isoformat()
                items.append({"name":name,"service":service,"severity":severity,"source":"Alertmanager","status":item.get("status","firing"),"summary":item.get("annotations",{}).get("summary",item.get("annotations",{}).get("description","")),"labels":labels,"starts_at":starts})
            results=[]
            for item in items:
                item["fingerprint"]=next((a.get("fingerprint") for a in data.get("alerts",[]) if a.get("labels",{}).get("alertname")==item["name"]),None)
                if item.get("status")=="resolved":
                    conn.execute("UPDATE alerts SET status='resolved' WHERE fingerprint=?",(item.get("fingerprint"),)); results.append({"status":"resolved"})
                else:
                    fp=item.get("fingerprint") or hashlib.sha256((item["name"]+item["service"]+json.dumps(item["labels"],sort_keys=True)).encode()).hexdigest()
                    exists=conn.execute("SELECT id FROM alerts WHERE fingerprint=? AND status='firing'",(fp,)).fetchone()
                    if not exists:
                        ident="ALT-"+uuid.uuid4().hex[:10].upper(); conn.execute("INSERT INTO alerts(id,fingerprint,name,service,severity,source,status,summary,labels,starts_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(ident,fp,item["name"],item["service"],item["severity"],item["source"],"firing",item["summary"],json.dumps(item["labels"]),item["starts_at"])); results.append({"id":ident,"deduplicated":False})
                    else: results.append({"id":exists["id"],"deduplicated":True})
            if webhook_integration_id: conn.execute("UPDATE integrations SET status='connected',last_sync=CURRENT_TIMESTAMP WHERE id=?",(webhook_integration_id,)); audit(conn,"integration.webhook_received",webhook_integration_id,{"alerts":len(items)})
            conn.commit(); return self.json(202,{"received":len(items),"results":results})
        if path == "/api/integrations":
            kind=data.get("kind",""); meta=next((x for x in CATALOG if x[0]==kind),None)
            if not meta: return self.json(400,{"error":"Unknown integration type"})
            name=(data.get("name") or meta[1]).strip(); endpoint=(data.get("endpoint") or "").strip()
            ident=str(uuid.uuid4()); conn.execute("INSERT INTO integrations(id,kind,name,endpoint) VALUES(?,?,?,?)",(ident,kind,name,endpoint)); audit(conn,"integration.create",ident,{"kind":kind,"name":name}); conn.commit(); row=dict(conn.execute("SELECT * FROM integrations WHERE id=?",(ident,)).fetchone())
            return self.json(201,row)
        if path == "/api/incidents":
            title=data.get("title","").strip(); service=data.get("service","").strip()
            if not title or not service: return self.json(400,{"error":"Title and service are required"})
            severity=data.get("severity","medium")
            if severity not in ("critical","high","medium","low"): return self.json(400,{"error":"Unsupported incident severity"})
            ident="INC-"+str(2500+conn.execute("SELECT COUNT(*) n FROM incidents").fetchone()["n"]+1)
            conn.execute("INSERT INTO incidents(id,title,service,severity,status,owner,description) VALUES(?,?,?,?,?,?,?)",(ident,title,service,severity,"Investigating",data.get("owner","Unassigned"),data.get("description",""))); conn.commit()
            conn.execute("INSERT INTO incident_timeline(id,incident_id,kind,actor,message) VALUES(?,?,?,?,?)",(str(uuid.uuid4()),ident,"created","local-user","Incident created.")); audit(conn,"incident.create",ident,{"service":service,"severity":severity}); conn.commit()
            return self.json(201,{"id":ident,"title":title,"service":service,"severity":severity,"status":"Investigating","owner":data.get("owner","Unassigned"),"description":data.get("description","")})
        if path == "/api/incidents/from-alerts":
            ids=data.get("alert_ids",[])
            if not isinstance(ids,list) or not ids or len(ids)>100 or any(not isinstance(i,str) for i in ids): return self.json(400,{"error":"Provide between one and 100 alert IDs"})
            marks=','.join('?' for _ in ids); alerts=conn.execute("SELECT * FROM alerts WHERE id IN ("+marks+")",ids).fetchall()
            if not alerts: return self.json(404,{"error":"No live alerts found"})
            service=data.get("service") or alerts[0]["service"]; title=data.get("title") or "Correlated alert: "+service; alert_severity=max((a["severity"] for a in alerts),key=lambda s:{"critical":5,"high":4,"warning":3,"medium":2,"info":1,"low":0}.get(s,0)); severity={"warning":"high","info":"low"}.get(alert_severity,alert_severity)
            ident="INC-"+uuid.uuid4().hex[:8].upper(); message=f"Incident created from {len(alerts)} alert(s): "+', '.join(a["id"] for a in alerts)
            conn.execute("INSERT INTO incidents(id,title,service,severity,status,owner,description) VALUES(?,?,?,?,?,?,?)",(ident,title,service,severity,"Investigating",data.get("owner","Unassigned"),data.get("description",message)))
            conn.execute("INSERT INTO incident_timeline(id,incident_id,kind,actor,message) VALUES(?,?,?,?,?)",(str(uuid.uuid4()),ident,"created","alert-correlation",message)); audit(conn,"incident.create_from_alerts",ident,{"alert_ids":ids}); conn.commit()
            return self.json(201,{"id":ident,"title":title,"service":service,"severity":severity,"status":"Investigating","alerts_linked":len(alerts)})
        if path.startswith("/api/incidents/") and path.endswith("/timeline"):
            ident=path.split("/")[3]; message=str(data.get("message","")).strip()
            if not message: return self.json(400,{"error":"Timeline message is required"})
            if not conn.execute("SELECT 1 FROM incidents WHERE id=?",(ident,)).fetchone(): return self.json(404,{"error":"Incident not found"})
            rowid=str(uuid.uuid4()); conn.execute("INSERT INTO incident_timeline(id,incident_id,kind,actor,message) VALUES(?,?,?,?,?)",(rowid,ident,"comment",data.get("actor","local-user"),message)); audit(conn,"incident.comment",ident,{}); conn.commit()
            return self.json(201,{"id":rowid,"incident_id":ident,"kind":"comment","message":message})
        if path == "/api/topology/nodes":
            label=str(data.get("label","")).strip(); kind=str(data.get("kind","service"))
            if not label or len(label)>160: return self.json(400,{"error":"Node label is required and must be 160 characters or fewer"})
            if kind not in ("service","workload","database","cluster","namespace","deployment","pod","node","cloud","external"): return self.json(400,{"error":"Unsupported topology node kind"})
            if data.get("state","unknown") not in ("unknown","healthy","warning","critical"): return self.json(400,{"error":"Unsupported topology state"})
            if not isinstance(data.get("metadata",{}),dict): return self.json(400,{"error":"Node metadata must be an object"})
            ident=str(data.get("id") or "node-"+uuid.uuid4().hex[:10]); conn.execute("INSERT INTO topology_nodes(id,label,kind,state,metadata) VALUES(?,?,?,?,?)",(ident,label,kind,data.get("state","unknown"),json.dumps(data.get("metadata",{})))); audit(conn,"topology.node.create",ident,{}); conn.commit(); return self.json(201,{"id":ident,"label":label,"kind":kind,"state":data.get("state","unknown")})
        if path == "/api/topology/edges":
            source=data.get("source"); target=data.get("target")
            if not source or not target or source==target: return self.json(400,{"error":"Distinct source and target are required"})
            if not conn.execute("SELECT 1 FROM topology_nodes WHERE id=?",(source,)).fetchone() or not conn.execute("SELECT 1 FROM topology_nodes WHERE id=?",(target,)).fetchone(): return self.json(404,{"error":"Both topology nodes must exist"})
            conn.execute("INSERT OR REPLACE INTO topology_edges(source,target,relationship) VALUES(?,?,?)",(source,target,data.get("relationship","depends_on"))); audit(conn,"topology.edge.create",source+"->"+target,{}); conn.commit(); return self.json(201,{"source":source,"target":target})
        if path == "/api/slo":
            service=str(data.get("service","")).strip(); name=str(data.get("name","Availability")).strip(); metric=data.get("metric","availability"); target=data.get("target"); query=str(data.get("query","")).strip(); integration_id=str(data.get("integration_id",""))
            try: target=float(target); window=int(data.get("window_days",30))
            except (TypeError,ValueError): return self.json(400,{"error":"Numeric target and window are required"})
            if not service or metric not in ("availability","latency_ms") or not 1<=window<=90 or not math.isfinite(target) or target<=0 or len(query)>1000: return self.json(400,{"error":"Invalid service, metric, target, query or window"})
            if metric=="availability" and target>100: return self.json(400,{"error":"Availability target cannot exceed 100"})
            if bool(query)!=bool(integration_id): return self.json(400,{"error":"Choose both a validated integration and a query, or leave both blank"})
            if integration_id:
                source=conn.execute("SELECT id FROM integrations WHERE id=? AND kind IN ('prometheus','victoriametrics') AND status='connected'",(integration_id,)).fetchone()
                if not source: return self.json(400,{"error":"SLO measurement requires a validated Prometheus-compatible integration"})
            ident="SLO-"+uuid.uuid4().hex[:10].upper(); conn.execute("INSERT INTO slos(id,service,name,objective,window_days,metric,target,integration_id,query) VALUES(?,?,?,?,?,?,?,?,?)",(ident,service,name,target,window,metric,target,integration_id,query)); audit(conn,"slo.create",ident,{"service":service,"measured":bool(query)}); conn.commit(); return self.json(201,{"id":ident,"service":service,"name":name,"target":target,"metric":metric,"window_days":window,"status":"configured_no_measurements" if not query else "measurement_configured"})
        if path == "/api/workflows":
            name=str(data.get("name","")).strip(); trigger=str(data.get("trigger","")).strip(); action=str(data.get("action","")).strip(); target=str(data.get("target","")).strip()
            if not all((name,trigger,action,target)): return self.json(400,{"error":"Name, trigger, action and target are required"})
            ident="WF-"+uuid.uuid4().hex[:10].upper(); conn.execute("INSERT INTO workflows(id,name,trigger,action,target,requires_approval,enabled) VALUES(?,?,?,?,?,?,?)",(ident,name,trigger,action,target,1,0)); audit(conn,"workflow.create",ident,{"enabled":False}); conn.commit(); return self.json(201,{"id":ident,"name":name,"enabled":False,"requires_approval":True,"execution":"not_configured"})
        if path.startswith("/api/workflows/") and path.endswith("/runs"):
            ident=path.split("/")[3]; wf=conn.execute("SELECT * FROM workflows WHERE id=?",(ident,)).fetchone()
            if not wf: return self.json(404,{"error":"Workflow not found"})
            if not wf["enabled"]: return self.json(409,{"error":"Workflow is disabled. Enable it only after configuring an execution runner and policy."})
            run="RUN-"+uuid.uuid4().hex[:10].upper(); status="pending_approval" if wf["requires_approval"] else "approved_pending_runner"
            conn.execute("INSERT INTO workflow_runs(id,workflow_id,status,requested_by,result) VALUES(?,?,?,?,?)",(run,ident,status,data.get("requested_by","local-user"),"No execution runner is configured; no action was executed.")); audit(conn,"workflow.run.request",run,{"workflow":ident}); conn.commit(); return self.json(202,{"id":run,"status":status,"executed":False,"message":"No action was executed."})
        if path.startswith("/api/workflow-runs/") and path.endswith("/approve"):
            run=path.split("/")[3]; cur=conn.execute("UPDATE workflow_runs SET status='approved_pending_runner',approved_by=? WHERE id=? AND status='pending_approval'",(data.get("approved_by","local-user"),run))
            if not cur.rowcount: return self.json(409,{"error":"Run is missing or not awaiting approval"})
            audit(conn,"workflow.run.approve",run,{}); conn.commit(); return self.json(200,{"id":run,"status":"approved_pending_runner","executed":False,"message":"Approved. No execution runner is configured; no action was executed."})
        if path == "/api/copilot":
            rawq=data.get("question",""); q=rawq.strip() if isinstance(rawq,str) else ""
            if not q or len(q)>1000: return self.json(400,{"error":"Enter a question of 1000 characters or fewer"})
            records=[]
            for r in conn.execute("SELECT id,name,service,severity,status,source,summary,starts_at FROM alerts ORDER BY starts_at DESC LIMIT 40"): records.append({"id":r["id"],"type":"alert","text":f"{r['service']}: {r['name']} ({r['severity']}, {r['status']}) — {r['summary']}","source":r["source"],"time":r["starts_at"]})
            for r in conn.execute("SELECT id,title,service,severity,status,owner,description,created_at FROM incidents ORDER BY created_at DESC LIMIT 30"): records.append({"id":r["id"],"type":"incident","text":f"{r['service']}: {r['title']} ({r['severity']}, {r['status']}, owner {r['owner']}) — {r['description']}","source":"OpsFabric incident","time":r["created_at"]})
            for r in conn.execute("SELECT id,service,name,metric,target,query FROM slos ORDER BY service"): records.append({"id":r["id"],"type":"slo","text":f"{r['service']} SLO {r['name']}: {r['metric']} target {r['target']}; query {'configured' if r['query'] else 'not configured'}","source":"OpsFabric SLO","time":"current configuration"})
            for r in conn.execute("SELECT id,label,kind,state FROM topology_nodes"): records.append({"id":r["id"],"type":"topology","text":f"Topology node {r['label']} ({r['kind']}, {r['state']})","source":"OpsFabric service topology","time":"current configuration"})
            for r in conn.execute("SELECT id,name,kind,status FROM integrations"): records.append({"id":r["id"],"type":"integration","text":f"Integration {r['name']} ({r['kind']}) status {r['status']}","source":"OpsFabric integration hub","time":"current configuration"})
            selected=rank_evidence(q,records)
            if not records and not getattr(self,"identity",None): selected=[{"id":"demo-checkout","type":"demo","text":"Checkout API p95 latency is 1.8 seconds; Orders DB connection pool is 87%; checkout-api v2.14.0 deployed recently.","source":"Sample workspace data","time":"demo"}]
            answer,mode=generate_copilot(q,selected)
            return self.json(200,{"mode":mode,"answer":answer,"evidence":selected,"question":q,"actions_executed":False})
        if path.startswith("/api/integrations/") and path.endswith("/validate"):
            ident=path.split("/")[3]; row=conn.execute("SELECT * FROM integrations WHERE id=?",(ident,)).fetchone()
            if not row: return self.json(404,{"error":"Integration not found"})
            endpoint=row["endpoint"].rstrip("/")
            if not endpoint: return self.json(400,{"error":"Configure an API endpoint before testing the connection"})
            parsed=urlsplit(endpoint)
            if parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment: return self.json(400,{"error":"Endpoint must be an HTTP(S) origin or base path without embedded credentials, query or fragment"})
            if row["kind"] not in ("prometheus","victoriametrics"): return self.json(501,{"error":"Connection validation is only implemented for Prometheus-compatible endpoints in this MVP"})
            try:
                req=urllib.request.Request(endpoint+"/api/v1/query?query=up",headers={"Accept":"application/json","User-Agent":"OpsFabric-local-MVP"})
                with urllib.request.urlopen(req,timeout=5) as res: payload=json.loads(res.read())
                if payload.get("status")!="success": raise ValueError("Prometheus query did not return success")
                conn.execute("UPDATE integrations SET status='connected',last_sync=CURRENT_TIMESTAMP WHERE id=?",(ident,)); audit(conn,"integration.validate",ident,{"status":"connected"}); conn.commit()
                return self.json(200,{"ok":True,"status":"connected","message":"Prometheus-compatible query succeeded","result_count":len(payload.get("data",{}).get("result",[]))})
            except (urllib.error.URLError,TimeoutError,ValueError,json.JSONDecodeError) as exc:
                conn.execute("UPDATE integrations SET status='error' WHERE id=?",(ident,)); audit(conn,"integration.validate",ident,{"status":"error"}); conn.commit()
                return self.json(502,{"ok":False,"status":"error","error":"Connection check failed: "+str(exc)[:240]})
        return self.json(404,{"error":"Not found"})
    def do_PATCH(self):
        path=urlparse(self.path).path.split("/"); data=self.body(); identity,blocked=self.authorize("/".join(path[:3]))
        if blocked: return
        roles=("admin",) if len(path)>2 and path[2] in ("workflows","workflow-runs","topology","slo","integrations") else ("admin","responder")
        if not self.allow_mutation(identity,roles): return
        conn=tenant_db(identity["organization_id"] if identity else None)
        if len(path)==4 and path[1]=="api" and path[2]=="alerts":
            ident=path[3]; status=data.get("status")
            if status not in ("acknowledged","resolved","firing"): return self.json(400,{"error":"Invalid alert status"})
            cur=conn.execute("UPDATE alerts SET status=? WHERE id=?",(status,ident))
            if cur.rowcount: audit(conn,"alert.status",ident,{"status":status}); conn.commit()
            return self.json(200,{"id":ident,"status":status}) if cur.rowcount else self.json(404,{"error":"Alert not found"})
        if len(path)==3 and path[1]=="api" and path[2]=="workflows":
            ident=path[2]; return self.json(404,{"error":"Workflow not found"})
        if len(path)==4 and path[1]=="api" and path[2]=="workflows":
            ident=path[3]; enabled=data.get("enabled")
            if not isinstance(enabled,bool): return self.json(400,{"error":"Enabled must be true or false"})
            cur=conn.execute("UPDATE workflows SET enabled=? WHERE id=?",(int(enabled),ident))
            if cur.rowcount: audit(conn,"workflow.enable" if enabled else "workflow.disable",ident,{"execution_runner":"not_configured"}); conn.commit()
            return self.json(200,{"id":ident,"enabled":enabled,"execution":"not_configured"}) if cur.rowcount else self.json(404,{"error":"Workflow not found"})
        if len(path)==4 and path[1]=="api" and path[2]=="incidents":
            ident=path[3]; status=data.get("status")
            if status not in ["Triggered","Acknowledged","Investigating","Mitigating","Resolved","Closed"]: return self.json(400,{"error":"Invalid incident status"})
            cur=conn.execute("UPDATE incidents SET status=? WHERE id=?",(status,ident))
            if cur.rowcount:
                conn.execute("INSERT INTO incident_timeline(id,incident_id,kind,actor,message) VALUES(?,?,?,?,?)",(str(uuid.uuid4()),ident,"status","local-user","Status changed to "+status)); audit(conn,"incident.status",ident,{"status":status})
            conn.commit()
            return self.json(200,{"id":ident,"status":status}) if cur.rowcount else self.json(404,{"error":"Incident not found"})
        return self.json(404,{"error":"Not found"})
    def do_DELETE(self):
        path=urlparse(self.path).path.split("/"); identity,blocked=self.authorize("/".join(path[:3]))
        if blocked: return
        if not self.allow_mutation(identity,("admin",)): return
        conn=tenant_db(identity["organization_id"] if identity else None)
        if len(path)==4 and path[1]=="api" and path[2]=="integrations":
            cur=conn.execute("DELETE FROM integrations WHERE id=?",(path[3],))
            if cur.rowcount: audit(conn,"integration.disconnect",path[3],{})
            conn.commit()
            if cur.rowcount and identity:
                central=identity_db(); central.execute("DELETE FROM webhook_tokens WHERE organization_id=? AND integration_id=?",(identity["organization_id"],path[3])); central.commit(); central.close()
            return self.json(200,{"deleted":bool(cur.rowcount)})
        return self.json(404,{"error":"Not found"})

class StaticHandler(Handler):
    def do_GET(self):
        if self.path.startswith("/api/"): return super().do_GET()
        relative=urlparse(self.path).path.lstrip("/")
        if relative.startswith("docs/"):
            path=(ROOT/relative).resolve(); allowed=ROOT/"docs"
        else:
            path=(ROOT/"web"/relative).resolve(); allowed=ROOT/"web"
        if path.is_dir(): path=ROOT/"web"/"index.html"; allowed=ROOT/"web"
        if not path.exists() or allowed not in path.parents and path != allowed/"index.html": path=ROOT/"web"/"index.html"
        data=path.read_bytes(); self.send_response(200); self.send_header("Content-Type",{ ".html":"text/html; charset=utf-8", ".css":"text/css; charset=utf-8", ".js":"text/javascript; charset=utf-8", ".md":"text/markdown; charset=utf-8"}.get(path.suffix,"application/octet-stream")); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)

if __name__ == "__main__":
    host=os.environ.get("OPSFABRIC_HOST","0.0.0.0"); port=int(os.environ.get("PORT","8000")); db()
    print(f"OpsFabric listening on http://{host}:{port}"); ThreadingHTTPServer((host,port),StaticHandler).serve_forever()
