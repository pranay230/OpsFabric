# AI coding agent instructions

Before changing this repository, read `PRODUCT_VISION.md`, then inspect the existing implementation and relevant docs. Treat the product vision as the end-to-end product contract and the **Current repository reality** section as the source of truth for what exists today. Do not claim roadmap features work when the implementation does not support them.

## Implementation expectations

- Preserve the OpsFabric goal: connect and coordinate existing SRE tools; do not invent fake live integration status or operational data.
- Keep demo content explicitly labeled in both UI and API responses. Report actual capability boundaries honestly.
- Use connector contracts and module boundaries. Avoid scattering provider-specific logic through unrelated UI and API code.
- Keep tenant, project, environment and authorization scope in all production data/API design. The local MVP now has basic bearer login, roles and per-organization SQLite files, but is not safe for shared or public deployment.
- Separate observed evidence, AI hypotheses, recommendations, approvals and executed actions. Never silently execute potentially disruptive actions.
- Add/update docs and regression tests for behavior changes. Tests should be deterministic and avoid external services unless a test explicitly uses a controlled mock.
- Preserve an easy local developer path. The current starter uses Python's standard library; explain any new dependency and provide reproducible setup.
- Use accessible labels and meaningful loading, empty, error and success states. Never encode success as static decoration.

## Current project map

- `server.py` — prototype JSON API, static server and local SQLite persistence.
- `web/` — browser UI.
- `docs/` — onboarding, architecture, API, security and development guides.
- `tests/` — standard-library regression tests.
- `PRODUCT_VISION.md` — complete product brief and delivery gates.

## Local workflow

- Start: `python server.py`
- Tests: `python -m unittest discover -s tests -v`
- Read the API reference before changing endpoint behavior.
- Keep generated databases, local secrets and runtime artifacts out of version control.
