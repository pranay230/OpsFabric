# Development guide

## Run and inspect

Requires Python 3.10+. Run `python server.py`, then open `http://localhost:8000`. The app uses only the standard library. Local records are written to `opsfabric.db`; use `OPSFABRIC_DB` to override its location. Set `PORT` to change the listen port.

## Automated tests

Run `python -m unittest discover -s tests -v`. The suite uses Python's standard library and exercises API health, catalog access and incident create/status behavior against a temporary SQLite database.

## Project layout

- `server.py` — local HTTP API, static asset server and SQLite persistence.
- `web/index.html`, `web/styles.css`, `web/app.js` — responsive browser application.
- `docs/` — onboarding, architecture, API and security notes.
- `deploy/helm/opsfabric/` — single-replica self-host starter chart with persistent SQLite and optional Alertmanager webhook token Secret.
- `tests/` — standard-library API regression tests.

## Adding a connector

1. Add catalog metadata with a stable connector ID and category.
2. Implement endpoint/config validation without claiming success before a real check.
3. Add health and sync behavior with bounded timeouts and structured failure details.
4. Normalize events while retaining source IDs, tenant IDs and native links.
5. Add lifecycle tests for invalid credentials, timeout, retry and disconnect.
6. Document permissions, network direction, supported versions and secret fields.

For production, replace the prototype server with separately testable API, connector and event-processing packages. Keep the UI API contract explicit and tenant-scoped. Add database migrations before evolving the local SQLite schema.

## Current product workflows

Alertmanager can send a bearer-token-protected webhook when `OPSFABRIC_ALERTMANAGER_TOKEN` is configured. Alerts are normalized, fingerprint-deduplicated and correlated by service/labels inside five minutes. Correlated alert groups can create incidents. SLO and topology definitions are persisted. Workflow requests and approvals are audited, but no external action runs because there is no execution runner. The local audit table is not tamper-proof and is not an enterprise audit system.

Copilot retrieves organization-scoped incidents, alerts, SLOs, integrations and topology records. Without provider configuration it returns a cautious local summary. An optional OpenAI-compatible endpoint can be configured with `OPSFABRIC_LLM_BASE_URL`, `OPSFABRIC_LLM_API_KEY` and `OPSFABRIC_LLM_MODEL`; this sends retrieved tenant evidence to that provider, so enable it only after reviewing data handling.
