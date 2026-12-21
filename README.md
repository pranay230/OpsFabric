# OpsFabric

**One Platform. Every Signal. Complete Reliability.**

OpsFabric is an SRE operations control plane concept for connecting an organization's existing monitoring, alerting, incident, infrastructure and delivery tools. This repository contains an interactive local MVP foundation with a dark enterprise interface, a small JSON API, SQLite-backed incident and integration records, clearly labeled demo operational data, onboarding and end-to-end product documentation.

## Start locally

Requires Python 3.10+. No package installation is needed.

```sh
python server.py
```

Open `http://localhost:8000`. The app creates `opsfabric.db` locally. Set `PORT` or `OPSFABRIC_DB` to override the port or database file. Docker users can run `docker compose up --build`.

## Current functionality

- Navigate the overview, integration marketplace, observability, alerts, incidents, topology, AI RCA, automation, SLO, Copilot, analytics and settings views.
- Add and disconnect named integration instances; validate a Prometheus-compatible endpoint through the API.
- Ingest normalized alerts (or authenticated Alertmanager webhooks), deduplicate fingerprints, correlate related alerts and create incidents from a group.
- Create incidents, update status and retain a local timeline.
- Store manual topology/SLO definitions and remediation workflow requests with approval and audit records.
- Explore clearly marked sample alerts, incidents, topology, SLOs and KPI data.
- Download a sample CSV and text report. Run in Docker Compose or use the single-replica Helm starter chart.
- Use the API and standard-library regression tests.

The catalog is broader than the implemented adapters. Alertmanager webhooks and Prometheus-compatible read-only validation are the implemented live ingress/validation paths; the other catalog entries are not live connectors. Demo values never represent connected customer telemetry. Workflow approval does not execute an action because no runner exists. This local starter is not production-ready and has no authentication, multi-tenant isolation, encrypted credential management, or enterprise audit storage.

## Product and engineering docs

- [Product vision and end-to-end implementation brief](PRODUCT_VISION.md)
- [First-run onboarding](docs/onboarding.html)
- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [Security boundaries](docs/security.md)
- [Deployment notes](docs/deployment.md)
- [Development guide](docs/development.md)
- [Implementation status by phase](docs/implementation-status.md)
- [AI coding agent instructions](AGENTS.md)

Run the automated tests with `python -m unittest discover -s tests -v`.
