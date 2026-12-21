# Security and governance notes

## Current starter boundary

This repository is a local product prototype, not a hardened multi-tenant service. It has no user login, organization-level isolation, SSO/OIDC, RBAC, rate limiting, credential vault or production audit log. The API binds to `0.0.0.0` by default for container usability; keep it on a trusted development network.

The integration form currently stores a name and endpoint only. It does not accept credentials. Prometheus validation makes an outbound HTTP request to the configured endpoint, so do not expose this unauthenticated route to untrusted users or networks. Production implementations must add URL allowlists, DNS/IP validation, egress controls and protections against SSRF and redirect abuse.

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

## Safe action model

Keep read-only lookup, diagnostics, recommendations and executable actions distinct in both API permissions and user interface. Every execution should have an actor, policy decision, approval evidence, target scope, idempotency key, result and rollback reference.
