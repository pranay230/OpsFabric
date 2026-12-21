# OpsFabric architecture (starter)

## Product boundaries

The initial application is a single-process local MVP. `server.py` serves the web assets and JSON API; `web/app.js` renders the product views; SQLite persists locally created integration records and incidents. Sample operational records are held separately and returned with explicit `mode: demo` metadata.

The intended production boundaries are:

1. **Control plane API** — tenant-scoped identity, configuration, query and governance APIs.
2. **Connector runtime** — independently deployable adapters with a common contract for validation, health, sync, retry and normalized events.
3. **Event pipeline** — durable ingestion, normalization, deduplication and correlation.
4. **Operational data services** — relational configuration, time-series access, event storage, search and topology.
5. **Intelligence and workflow** — evidence retrieval, explainable hypotheses and approval-gated actions.
6. **Web client** — module navigation, dashboards, incident collaboration and audit-visible workflows.

## Connector contract

Each connector should declare an ID, category, capabilities and configuration schema. Runtime operations should expose `validate`, `health`, `sync`, `disconnect` and structured log output. Every event and record must carry organization, integration instance and source identifiers. Connector-specific secrets belong in an external secret manager or an envelope-encrypted store, never ordinary configuration rows.

The starter catalog is in `server.py`. Prometheus-compatible endpoint validation is implemented as a read-only query. Other entries are catalog-only and must not be represented as connected until their adapter performs a real health check.

## Event flow target

`source → connector → validated normalized envelope → durable event bus → deduplication/correlation → alert and incident API → websocket fanout`

Correlation should retain source event IDs and explain grouping with timestamps, shared labels, topology edges and deployment context. Keep raw evidence links to the originating system.

## Data and tenant boundaries

Use organization-scoped keys and database row-level enforcement in a production datastore. Authorize each query and mutation at the API boundary. Tenant ID must be part of cache keys, event partition keys and object storage paths. The local starter issues bearer sessions and routes each organization's records to a separate SQLite file. This is a local isolation prototype; SQLite file separation is not a substitute for tested production tenant isolation, backup controls or a managed database.

## Deployment evolution

Start local development with the supplied single-process server. A production evolution can introduce FastAPI, PostgreSQL, Redis, a durable event bus and a separately deployed connector agent when actual throughput, HA or network isolation requirements justify each component. Keep agent-initiated outbound communication as the default hybrid network pattern.
