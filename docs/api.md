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
| GET | `/alerts` | Sample alert records with `mode: demo`. |
| GET | `/incidents` | Local incidents followed by sample records. |
| POST | `/incidents` | Create `{ "title", "service", "severity", "description" }`. |
| PATCH | `/incidents/{id}` | Update `{ "status" }` for a locally stored incident. |
| GET | `/dashboard` | Dashboard summary and sample service activity. |
| GET | `/topology` | Sample dependency graph. |
| GET | `/slo` | Sample SLO data. |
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

Validation failures return 400, missing records return 404, unsupported connector validation returns 501, and a failed endpoint check returns 502. There is no rate limiting, authentication, pagination, WebSocket API or production-grade audit trail in this starter.
