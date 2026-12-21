# Security and governance notes

## Current starter boundary

This repository is a local product prototype, not a hardened multi-tenant service. It now supports organization registration, scrypt password hashes, expiring opaque bearer sessions, basic admin/responder/viewer role checks, member creation and separate SQLite files per organization. Set `OPSFABRIC_REQUIRE_AUTH=1` to require sessions on API routes. Self-registration is enabled by default for local setup and can be disabled with `OPSFABRIC_ALLOW_SIGNUP=0`.

These controls are a development foundation, not production identity. There is no SSO/OIDC, MFA, rate limiting, password reset, invite lifecycle, session rotation/revocation UI, central secrets vault, Postgres or tamper-resistant audit service. The API binds to `0.0.0.0` by default for container usability; keep it on a trusted development network.

The integration form currently stores a name and endpoint only. It does not accept credentials. Prometheus validation makes an outbound HTTP request to the configured endpoint, so do not expose this prototype to untrusted networks. Production implementations must add URL allowlists, DNS/IP validation, egress controls and protections against SSRF and redirect abuse.

## Production requirements

- Authenticate every user and service; enforce tenant and project scopes server-side.
- Encrypt connector credentials using a managed KMS or secret manager. Never log secret values.
- Apply least-privilege connector identities and scoped integration access policies.
- Validate endpoint destinations and enforce egress network boundaries.
- Record immutable audit events for configuration, access and remediation decisions.
- Require human approval for disruptive operations unless a narrowly scoped policy explicitly permits automation.
- Isolate tenant storage, caches, event streams and exports; test cross-tenant access denial.
- Apply request limits, input bounds, dependency updates and security monitoring.
- Use TLS in transit and backups with tested restore procedures.

## Optional Copilot provider

`OPSFABRIC_LLM_BASE_URL`, `OPSFABRIC_LLM_API_KEY` and `OPSFABRIC_LLM_MODEL` opt into an OpenAI-compatible chat completions provider. When all three are set, tenant-scoped evidence is sent to that endpoint. HTTPS is required except for localhost development endpoints. Review its data processing and retention terms before enabling. The key is read from the process environment and is never saved to SQLite. If the provider is unset or unreachable, the app returns a local evidence summary and labels the result accordingly.

## Safe action model

Keep read-only lookup, diagnostics, recommendations and executable actions distinct in both API permissions and user interface. Every execution should have an actor, policy decision, approval evidence, target scope, idempotency key, result and rollback reference.
