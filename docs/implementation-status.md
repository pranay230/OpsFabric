# Implementation status

This status tracks verified code in this repository. A UI card or catalog entry alone does not count as a working feature.

| Phase / area | Implemented in local starter | Still required for the product phase gate |
|---|---|---|
| Foundation | Local API, organization registration/login, expiring bearer sessions, admin/responder/viewer checks, member creation, isolated SQLite file per organization, integration catalog, browser account form, docs, Compose, one-replica Helm | SSO/MFA, password reset, invitations, project/environment scope, hardened production isolation, migrations, Postgres, secrets vault, production audit, multi-replica operation |
| Prometheus / VictoriaMetrics | Read-only `up` validation and bounded read-only PromQL query API/UI | Provider auth, query builder/discovery, health/sync workers, retry logs and secure credentials |
| Alertmanager | Bearer-token webhook, normalize common fields, fingerprint dedupe, resolve event handling | Connector lifecycle UI/config, retries, signatures/rotation, richer mappings and source delivery monitoring |
| Other listed integrations | Catalog listing and instance metadata | Real adapters, per-provider auth, health checks, sync status and integration-specific configuration |
| Alerts and incidents | Normalized alert API, correlation explanation, alert acknowledgement, create incident from alert group, status and local timeline | Durable event broker, high-volume grouping, lifecycle policies, on-call schedules, external incident sync and communications |
| Topology | Persist manually created nodes and edges; display graph | Kubernetes/cloud/OTel discovery, relationship provenance and freshness, permissions, incident blast-radius analysis |
| RCA / Copilot | Tenant-scoped lexical retrieval over stored alerts/incidents/SLOs/integrations/topology, cautious local summary, optional OpenAI-compatible provider, evidence IDs and no action execution | Real logs/metrics/traces/deployments/docs adapters, vector/RAG pipeline, model policy/telemetry, evaluations and provider governance |
| SLO / analytics | Persist SLO definitions; query a validated Prometheus source for one numeric instant result, compute availability breach/error budget, compute local incident MTTR and alert source-to-ingest delay, approximate alert grouping noise, CSV/text export | Multi-window SLI semantics, latency distribution/budget handling, query validation and safer query policy, schedules, PDF and wider KPI sources |
| Automation | Persist disabled workflow definitions, request/approval status and audit entries; no action execution | Workflow runner, scoped integrations, conditions, idempotency, cancellation, rollback, policy engine and durable execution |
| Enterprise deployment | Docker Compose and a Helm chart for one process with SQLite PVC | Secure production configuration, HA database, ingress/TLS integration, backup/restore, agent architecture, SSO, RBAC and Terraform |

## Test evidence

`python -m unittest discover -s tests -v` currently exercises the local API handler functions in-process, including account creation/login, role denial and cross-organization incident isolation. It does not replace multi-process, browser, deployment, load, security or provider contract tests. The UI scripts are syntax-checked with a JavaScript parser; no browser runtime is bundled in this workspace.

## Deployment warning

The Helm chart is for evaluation of packaging and health probes. Use `OPSFABRIC_REQUIRE_AUTH=1` outside a local single-user workspace. The prototype must not be exposed to a public network. The optional Alertmanager bearer secret only protects that webhook route; it is not general API authentication.
