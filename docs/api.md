# Local MVP API

Base URL: `http://localhost:8000/api`. Responses are JSON. Protected routes can require prototype bearer authentication when configured; the server is intended for local development only.

## Identity and organizations

Organization registration/login are available in the local starter. Registration is enabled unless `OPSFABRIC_ALLOW_SIGNUP=0`; set `OPSFABRIC_REQUIRE_AUTH=1` to require a bearer session for protected APIs. Sessions last 12 hours. Each organization routes to its own SQLite file. Passwords use scrypt hashes. These are prototype controls, not SSO or production identity.

| Method | Path | Behavior |
|---|---|---|
| POST | `/auth/register` | Create `{ "organization", "email", "password" }`; password minimum 12 chars; returns bearer token. |
| POST | `/auth/login` | Login with email/password and optional `organization_slug`; returns bearer token. |
| POST | `/auth/logout` | Revoke the current token. |
| GET | `/auth/me` | Return current user and organization. |
| GET | `/organizations/current` | Read organization profile. |
| GET | `/organizations/members` | List users in the current organization. |
| POST | `/organizations/members` | Admin adds a user with email, temporary password and role (`admin`, `responder`, `viewer`). |

Send `Authorization: Bearer <access_token>` for protected APIs. Admins manage integrations, topology, SLOs, workflows and members. Responders can manage incidents and alerts. Viewers have read-only access.

| Method | Path | Behavior |
|---|---|---|
| GET | `/health` | Process health and local mode. |
| GET | `/catalog` | Integration catalog and categories. |
| GET | `/integrations` | Configured local integration instances. |
| POST | `/integrations` | Add `{ "kind", "name", "endpoint" }`; starts disconnected. |
| POST | `/integrations/{id}/validate` | Validate Prometheus/VictoriaMetrics endpoint with a read-only `up` query. |
| POST | `/integrations/{id}/webhook-token` | Admin rotates an Alertmanager instance token; returned once. |
| GET | `/metrics/query?integration_id=...&query=...` | Run a bounded-length read-only PromQL query on a validated Prometheus-compatible instance. |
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
| POST | `/slo` | Store `{ "service", "name", "metric", "target", "window_days", "integration_id", "query" }`. A bound validated PromQL instant query is evaluated on read; a definition without both source and query remains unmeasured. |
| GET | `/workflows` | List definitions, requests and statuses. |
| POST | `/workflows` | Save a disabled workflow definition requiring approval. |
| PATCH | `/workflows/{id}` | Enable or disable a definition. |
| POST | `/workflows/{id}/runs` | Request a governed run. No runner is configured, so no action executes. |
| POST | `/workflow-runs/{id}/approve` | Record approval; this does not execute without a runner. |
| GET | `/audit` | List local application audit events. |
| GET | `/analytics` | Sample operational KPI data. |
| POST | `/copilot` | Retrieve organization-scoped evidence and return a local summary, or call the explicitly configured LLM provider. |

Incident statuses accepted by PATCH: `Triggered`, `Acknowledged`, `Investigating`, `Mitigating`, `Resolved`, `Closed`. The current client supports creation/status updates; sample incidents cannot be modified.

## Example

```sh
curl -X POST http://localhost:8000/api/incidents \
  -H 'Content-Type: application/json' \
  -d '{"title":"Checkout latency elevated","service":"Checkout API","severity":"high"}'
```

## Errors and limits

Validation failures return 400, missing records return 404, unsupported connector validation returns 501, and a failed endpoint check returns 502. The prototype has no rate limiting, project/environment scopes, pagination, WebSocket API or production-grade audit trail. Per-organization SQLite files are a local isolation measure only; local audit events are not tamper-proof.
