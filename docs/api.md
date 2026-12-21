# Local MVP API

Base URL: `http://localhost:8000/api`. Responses are JSON. The starter has no authentication and is intended for local development only.

| Method | Path | Behavior |
|---|---|---|
| GET | `/health` | Process health and local mode. |
| GET | `/catalog` | Integration catalog and categories. |
| GET | `/integrations` | Configured local integration instances. |
| POST | `/integrations` | Add `{ "kind", "name", "endpoint" }`; starts disconnected. |
| POST | `/integrations/{id}/validate` | Validate Prometheus/VictoriaMetrics endpoint with a read-only `up` query. |
| DELETE | `/integrations/{id}` | Disconnect and delete an instance. |
| GET | `/alerts` | Normalized live records when present; otherwise sample records with `mode: demo`. |
| GET | `/alerts/correlations` | Rule-based groups with common service/labels and a five-minute explanation. |
| POST | `/alerts` | Ingest a normalized alert; deduplicates active fingerprints. |
| PATCH | `/alerts/{id}` | Change a live alert to `acknowledged`, `resolved` or `firing`. |
| POST | `/webhooks/alertmanager` | Alertmanager webhook receiver when `OPSFABRIC_ALERTMANAGER_TOKEN` is configured. Bearer token required. |
| GET | `/incidents` | Local incidents followed by sample records. |
| POST | `/incidents` | Create `{ "title", "service", "severity", "description" }`. |
| PATCH | `/incidents/{id}` | Update `{ "status" }` for a locally stored incident. |
| POST | `/incidents/{id}/timeline` | Add an incident comment with `{ "message" }`. |
| GET | `/incidents/{id}/timeline` | Retrieve timeline entries. |
| POST | `/incidents/from-alerts` | Create an incident linked to stored alert IDs. |
| GET | `/incidents/{id}/rca` | Return same-service alert evidence and a cautious correlation summary; no evidence returns no hypothesis. |
| GET | `/dashboard` | Dashboard summary and sample service activity. |
| GET | `/topology` | Manual graph when configured; otherwise sample dependency graph. |
| POST | `/topology/nodes` | Add a manual topology node. |
| POST | `/topology/edges` | Add a dependency edge between existing nodes. |
| GET | `/slo` | Configured SLOs or sample SLO data. |
| POST | `/slo` | Store an objective; returns `configured_no_measurements` until a metric query is mapped. |
| GET | `/workflows` | List definitions, requests and statuses. |
| POST | `/workflows` | Save a disabled workflow definition requiring approval. |
| PATCH | `/workflows/{id}` | Enable or disable a definition. |
| POST | `/workflows/{id}/runs` | Request a governed run. No runner is configured, so no action executes. |
| POST | `/workflow-runs/{id}/approve` | Record approval; this does not execute without a runner. |
| GET | `/audit` | List local application audit events. |
| GET | `/analytics` | Sample operational KPI data. |
| POST | `/copilot` | Return a demo answer with evidence labels. |

Incident statuses accepted by PATCH: `Triggered`, `Acknowledged`, `Investigating`, `Mitigating`, `Resolved`, `Closed`. The current client supports creation/status updates; sample incidents cannot be modified.

## Example

```sh
curl -X POST http://localhost:8000/api/incidents \
  -H 'Content-Type: application/json' \
  -d '{"title":"Checkout latency elevated","service":"Checkout API","severity":"high"}'
```

## Errors and limits

Validation failures return 400, missing records return 404, unsupported connector validation returns 501, and a failed endpoint check returns 502. There is no rate limiting, authentication, tenant isolation, pagination, WebSocket API or production-grade audit trail in this starter. Local audit events are not tamper-proof.
