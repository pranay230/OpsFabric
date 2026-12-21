# Implementation status

This status tracks verified code in this repository. A UI card or catalog entry alone does not count as a working feature.

| Phase / area | Implemented in local starter | Still required for the product phase gate |
|---|---|---|
| Foundation | Local API, SQLite persistence, integration catalog, browser workspace, onboarding, API docs, Docker Compose, one-replica Helm chart | Authentication, org/team/environment management, tenant-scoped authorization, migrations, Postgres, secrets vault, production audit, multi-replica operation |
| Prometheus / VictoriaMetrics | Read-only Prometheus-compatible `up` query validation | Authenticated query config, metric discovery/query, health/sync workers and retry logs |
| Alertmanager | Bearer-token webhook, normalize common fields, fingerprint dedupe, resolve event handling | Connector lifecycle UI/config, retries, signatures/rotation, richer mappings and source delivery monitoring |
| Other listed integrations | Catalog listing and instance metadata | Real adapters, per-provider auth, health checks, sync status and integration-specific configuration |
| Alerts and incidents | Normalized alert API, correlation explanation, alert acknowledgement, create incident from alert group, status and local timeline | Durable event broker, high-volume grouping, lifecycle policies, on-call schedules, external incident sync and communications |
| Topology | Persist manually created nodes and edges; display graph | Kubernetes/cloud/OTel discovery, relationship provenance and freshness, permissions, incident blast-radius analysis |
| RCA / Copilot | Evidence endpoint for related locally stored alerts; demo Copilot answer | Authorized retrieval over real logs/metrics/traces/deployments/docs, LLM abstraction, citations, model controls and evaluations |
| SLO / analytics | Persist SLO definitions; sample analytics and export | Metric query mapping, real windowed SLI/error budget calculations, schedule, PDF, scoped reporting and definition semantics |
| Automation | Persist disabled workflow definitions, request/approval status and audit entries; no action execution | Workflow runner, scoped integrations, conditions, idempotency, cancellation, rollback, policy engine and durable execution |
| Enterprise deployment | Docker Compose and a Helm chart for one process with SQLite PVC | Secure production configuration, HA database, ingress/TLS integration, backup/restore, agent architecture, SSO, RBAC and Terraform |

## Test evidence

`python -m unittest discover -s tests -v` currently exercises the local API handler functions in-process. It does not replace multi-process, browser, deployment, load, security or provider contract tests. The UI scripts are syntax-checked with a JavaScript parser; no browser runtime is bundled in this workspace.

## Deployment warning

The Helm chart is for evaluation of packaging and health probes. The server has no login or tenant isolation and must not be exposed to a public or shared network. The optional Alertmanager bearer secret only protects that webhook route; it is not general API authentication.
