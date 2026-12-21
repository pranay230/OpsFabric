# OpsFabric product vision and end-to-end implementation brief

**Tagline:** One Platform. Every Signal. Complete Reliability.  
**Product philosophy:** CONNECT → DISCOVER → CORRELATE → ANALYSE → REMEDIATE → OPTIMISE.

This document is the durable product contract for engineers and AI coding tools working in this repository. Read it with `AGENTS.md` before making product or architecture changes. The current repository is an early local MVP that demonstrates the direction; the requirements below describe the intended product, not a claim that every capability is already implemented.

## 1. Product intent

OpsFabric is an intelligent SRE operations control plane for organizations that already run monitoring, observability, incident, cloud, Kubernetes, delivery and communication tools. It connects and coordinates those tools so reliability teams can understand an operational problem, investigate evidence and manage a safe response from one place. It complements the customer's existing systems and preserves links back to their native experiences.

The product must turn operational data into explainable workflows. It must distinguish observed facts, inferred relationships, AI hypotheses, recommendations and executed actions. A hypothesis is never displayed as a confirmed cause without independent confirmation. A recommended or potentially disruptive action cannot silently become an executed action.

## 2. Users and jobs

- **On-call responder:** find what is broken, see relevant alerts and service context, coordinate response and communicate status.
- **SRE/platform engineer:** connect tools, inspect service and infrastructure relationships, reduce alert noise, manage SLOs and improve operational workflows.
- **Incident commander:** assign ownership, track a configurable lifecycle, preserve the timeline and produce a post-incident review.
- **Engineering/service owner:** understand service health, deployment context, reliability objectives and recurring risks.
- **Organization administrator/security owner:** manage users, teams, environments, connector policies, secrets, governance and audit evidence.

The core response path is: a signal arrives; the platform normalizes and groups it with explainable evidence; an authorized person reviews or creates an incident; context is gathered from permitted sources; responders decide on a mitigation; any governed action is approved and audited; the service is verified; the incident is resolved and reviewed; reliability trends inform follow-up work.

## 3. Product principles

1. **Connect, do not replace.** Existing observability and workflow systems remain systems of record where configured. Keep native URLs and source identifiers.
2. **Evidence before assertion.** Show source, time, freshness, scope and demo/live provenance for operational claims.
3. **Human control over risk.** Make action permissions visible; keep destructive or disruptive work approval-gated unless an authorized policy explicitly permits automatic execution.
4. **Tenant boundaries everywhere.** Organization, project and environment scope apply to APIs, data, events, caches, AI retrieval, logs and exports.
5. **Useful failure states.** Show loading, empty, stale, partial, disconnected, unauthorized, rate-limited and error states. Never display a green connected state as decoration.
6. **Composable integrations.** Add connectors through a stable contract, not provider-specific branches spread across the core.
7. **Operationally practical.** Preserve source evidence and explain why alerts correlate, services relate or an RCA hypothesis is suggested.
8. **Incremental complexity.** Introduce infrastructure when a product need justifies it; keep an effective local development path.

## 4. End-to-end module requirements

### 4.1 Organization, identity and administration

Support organizations, teams, projects and environments. Authenticate users and services; support RBAC and eventually SSO/OIDC. Every request is authorized against tenant scope. Administrators manage members, roles, integration policies, lifecycle configuration, audit events, retention and environment access. Provide secure onboarding and explicit ownership for a newly created organization.

### 4.2 Integration Hub

Provide a searchable marketplace grouped by Metrics, Logs, Traces, Alerting, Incident Management, Infrastructure, CI/CD and Communication. Support multiple named instances per connector. Each instance has lifecycle controls, an endpoint/configuration schema, safe credential handling, real validation, health, sync state/time, structured logs, retry state, disconnect and provider-specific settings. Never infer success from saved configuration.

Initial connector targets: Prometheus, VictoriaMetrics, Grafana, Alertmanager, Kubernetes, Slack. Follow with Datadog, New Relic, CloudWatch, Elasticsearch/OpenSearch/Loki/Splunk, OpenTelemetry/Jaeger/Tempo, PagerDuty/Opsgenie, ServiceNow/Jira/incident.io, AWS/Azure/GCP, EKS/AKS/GKE, Jenkins/GitLab/GitHub Actions/ArgoCD and Microsoft Teams.

Connector contract: metadata and category; configuration schema; validate; health; initial and incremental sync; disconnect; retry/backoff; structured diagnostics; capability declarations; secret references; source links; normalized records with tenant, instance, source ID and observed time. Use an outbound customer-side agent for private endpoints in hybrid deployments.

### 4.3 Unified Observability

Aggregate and link to existing metrics, logs, traces and native dashboards. Provide health overviews with time range, environment, cluster and application filters. Cover infrastructure, Kubernetes, services, databases, availability, latency, errors and throughput when source capabilities permit. Clearly distinguish unavailable data from a healthy value. A service view should link to relevant alerts, incidents, topology, metrics, logs and traces without pretending a source is connected.

### 4.4 Intelligent Alert Management

Ingest source events, retain original payload/reference, normalize common fields, deduplicate with stable fingerprints, group in configurable time windows, classify severity, suppress with visible rules, enrich with topology/deployment metadata, and track alert lifecycle, acknowledgement and assignment. Explain every correlation with evidence such as common labels, time proximity, topology edges, Kubernetes ownership or deployment timing. Make grouping inspectable and reversible.

### 4.5 Incident Management

Create incidents manually or by policy. Support configurable severity, priority, ownership, on-call/escalation, lifecycle, timeline, comments, collaboration, communications, resolution and postmortem. Default lifecycle: Triggered → Acknowledged → Investigating → Mitigating → Resolved → Closed. State transitions are tenant-configurable and permission-checked. Integrate with existing incident systems without creating duplicate incidents blindly. Track MTTD, acknowledgement time and MTTR with defined calculation windows.

### 4.6 Service dependency mapping

Build a graph of services, clusters, namespaces, deployments, pods, nodes, databases, cloud resources and external dependencies from telemetry metadata, Kubernetes/cloud APIs and user edits. Record edge provenance and freshness. Permit manual edits with actor and timestamp. Highlight incident blast radius with uncertainty and navigation to evidence. Do not claim automatic discovery for unsupported sources.

### 4.7 AI root cause analysis

For an incident, retrieve only authorized evidence from relevant services, metrics, logs, traces, Kubernetes events, changes and historical incidents. Produce candidate causes, confidence, evidence citations, counter-evidence/data gaps and recommended next read-only checks. Separate observed evidence from inference. Preserve prompt/model/version metadata where required by governance. Never take remediation actions directly from generated text.

### 4.8 Remediation workflows

Provide predefined and custom workflows with conditions, bounded retries, idempotency, approval policies, execution status, cancellation, rollback plan and audit record. Integrate with Kubernetes, cloud and CI/CD providers only through explicit scoped credentials and connector capabilities. Default potentially disruptive actions to human approval. Show exact target and expected impact before approval. A demo or unavailable runner must never report execution success.

### 4.9 SLO and reliability management

Allow service owners to define SLIs and rolling-window SLOs for availability, latency and other supported measures. Calculate error budget with documented query/window semantics. Show compliance, consumption, burn alerts, history and scorecards. Support SLA reporting as a distinct concept from internal SLOs. Never present demo calculations as customer measurements.

### 4.10 AI SRE Copilot

Answer natural language questions using authorization-scoped integrations, topology, incidents and operational documentation. Tool use must be explicit and classified as read-only, diagnostic, recommendation or action. Cite evidence, timestamps and source. Identify missing/unavailable context. Request approval through the governed action flow for permitted actions; refuse or redirect unauthorized actions. Do not expose one tenant's context to another.

### 4.11 Analytics and reporting

Define consistent, inspectable metrics for MTTR, MTTD, incident frequency, alert volume/noise, SLO compliance, error budget, change failure, deployment frequency, availability and recurrence. Support daily, weekly and monthly reports by team, application and environment. CSV and PDF exports must respect the same access scope and clearly label time range, timezone and data coverage.

## 5. Navigation and primary experience

The main navigation is Overview, Integrations, Observability, Alerts, Incidents, Service Topology, AI RCA, Automation, SLO & Reliability, AI Copilot, Analytics and Settings. Navigation destinations must be functional, with meaningful loading, empty, error and populated states. The Overview summarizes operational health, active incidents, critical alerts, integration health, availability, SLOs, deployments, infrastructure and evidence-backed insights. New organization onboarding should guide workspace setup, environment/service registration and first connector validation before claiming useful live data.

The interface must work on desktop and smaller screens, use a coherent design system, support light and dark modes, keyboard navigation and accessible status semantics. Favor progressive disclosure for complex incident evidence and connector configuration.

## 6. Architecture target

Use modular boundaries and versioned, well-defined APIs. Target a TypeScript React/Next.js UI and Python/FastAPI services. PostgreSQL is the production system of record; Redis is for bounded cache/coordination use; a durable event system is introduced for ingestion volume and replay needs. OpenTelemetry instruments the platform itself. Use Temporal or an equivalent durable workflow engine when long-running workflows require it. Keep AI behind a provider abstraction with retrieval and policy enforcement. Add vector search only for an evidenced retrieval use case. Package local development with Docker Compose; provide Kubernetes and Helm deployment assets and Terraform only as infrastructure becomes actionable.

Suggested bounded services: identity/tenant, connector registry/runtime, ingestion and event normalization, alert/correlation, incident API, service graph, SLO/query, workflow orchestration, AI gateway/retrieval, analytics/reporting, audit. A modular monolith is acceptable for early phases if module contracts are kept explicit and extraction remains possible.

## 7. Core data contracts

All tenant data is scoped to an organization and, where applicable, project/environment. Core records include Organization, User, Membership/Role, Team, Project, Environment, Service, IntegrationType, IntegrationInstance, SecretReference, SyncRun, SourceEvent, NormalizedAlert, CorrelationGroup, Incident, TimelineEntry, TopologyNode, TopologyEdge, SLI, SLO, Workflow, Approval, Execution, AuditEvent and Report.

Persist stable IDs, created/updated timestamps and provenance. Operational records also need source, source ID, observed time, ingestion time and freshness. Secrets are references to encrypted values, never plaintext fields. Store audit actor, scope, action, decision and outcome. Define migrations before evolving production schemas.

## 8. API and event expectations

Use REST APIs for resource lifecycle and query operations, with explicit tenant authorization and pagination. Use WebSockets or server-sent events only for actual live update needs. Event schemas are versioned and idempotently consumable. Every ingest path should tolerate duplicate delivery and retain source references. Publish OpenAPI docs from the API implementation. Return structured errors with stable codes and safe user-facing messages.

## 9. Security and enterprise requirements

Implement multi-tenant isolation, RBAC, secure API authentication, OIDC/SSO, audit logging, encrypted credentials, managed secret integration, request limits, network/east-west policies, connector access scopes, retention and export controls. Hybrid agents initiate outbound authenticated connections where possible and support rotation, revocation, upgrade and health reporting. Security design includes SSRF controls around user-supplied endpoints, egress allowlists, DNS rebinding protections, TLS verification, log redaction and connector least privilege.

## 10. Delivery phases and acceptance gates

### Phase 1 — Foundation and MVP

Implement authentication, tenant isolation, organization administration, connector framework and marketplace; real Prometheus, VictoriaMetrics, Grafana, Alertmanager, Kubernetes and Slack adapters; alert ingestion and unified alert views; basic incident lifecycle; onboarding; API docs, migrations, structured logs, tests and local Docker Compose.

**Gate:** a new isolated organization can authenticate, configure and validate supported sources, see accurately labeled live data, create/manage incidents, and cannot access another organization’s data. Failed source connections are visible and diagnosable.

### Phase 2 — SRE intelligence

Add explainable correlation, topology discovery, AI RCA, Copilot, historical incident context and analytics. Ensure evidence permissions and provenance cross all tool boundaries.

**Gate:** responders can inspect why alerts correlate, review sourced facts behind hypotheses, identify data gaps and generate incident analysis without unapproved side effects.

### Phase 3 — Automation

Add connector-backed remediation workflows, Kubernetes/cloud/delivery actions, approval, audit, cancellation and rollback support.

**Gate:** every run is scoped, idempotent where possible, authorized, observable and auditable; disruptive work needs the configured approval or policy.

### Phase 4 — Enterprise reliability

Add advanced SLO/error budget analysis, predictive reliability where supported, advanced reporting, enterprise SSO, self-hosted packaging and hybrid agents.

**Gate:** documented deploy/upgrade/backup/restore procedures, enterprise isolation and access controls, and a supportable customer-managed network model.

## 11. Current repository reality

The current starter has a standard-library Python HTTP server, a responsive static browser UI, local SQLite persistence for integration metadata, incidents, alerts, manual topology/SLO definitions, workflows and local audit entries. It supports organization registration, scrypt password hashes, expiring bearer sessions, basic roles, member creation and per-organization SQLite files; integration add/disconnect; Prometheus-compatible endpoint validation and read-only PromQL queries; authenticated per-organization Alertmanager webhook tokens; fingerprint deduplication; explainable time/service/label correlation; incident creation from alerts; incident status/timeline; manual topology edits; query-backed SLO measurements where configured; locally computed incident/alert metrics; tenant-scoped lexical Copilot retrieval with an optional OpenAI-compatible provider; evidence lookup for local RCA summaries; sample dashboards and reports. It includes Docker packaging, a single-replica Helm starter and standard-library tests.

The current starter does **not** provide production identity/tenant guarantees, connector credential storage, broad live integration adapters, integration log/retry workers, real service metric queries, Kubernetes/cloud discovery, LLM/RAG integration, executable workflows, SSO/MFA, audit-grade records, Postgres migrations, WebSockets, PDF generation or Terraform. The Helm chart is a single-replica SQLite starter, not an HA or production-secure deployment. Keep these limits visible in product UI and docs until implemented and verified.

## 12. Definition of done for future work

A feature is done when its API/data behavior and user flow work; permissions and tenant scope are enforced; loading, empty, failure and stale states are covered; demo/live provenance is accurate; logs and audit behavior are defined; docs are updated; and relevant automated tests pass. A connector is not complete because it appears in the marketplace. A workflow is not complete because a suggested action card renders. An AI capability is not complete without sourced evidence, authorization-aware retrieval, uncertainty and safe action boundaries.
