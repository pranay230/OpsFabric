# Local and self-hosted starter deployment

## Docker Compose

```sh
docker compose up --build
```

Open `http://localhost:8000`. Compose keeps the SQLite file in the named `opsfabric-data` volume. The container is a local evaluation artifact and does not include production identity, TLS termination, backups or tenant isolation.

## Helm evaluation chart

Build and publish or load the image into the target cluster, then install:

```sh
docker build -t opsfabric:local .
helm upgrade --install opsfabric ./deploy/helm/opsfabric \
  --set image.repository=opsfabric --set image.tag=local
kubectl port-forward service/opsfabric-opsfabric 8000:8000
```

The chart creates one Deployment, ClusterIP Service and ReadWriteOnce PVC. It has health probes and runs the container as a non-root UID. It is not HA; SQLite is not suitable for multiple replicas or production SaaS. Add TLS/ingress and network controls at the customer's edge if using it for isolated evaluation.

The chart requires authentication. On first open, use **Sign in / Create org** to register the first workspace administrator. Disable self-registration after onboarding with `--set auth.allowSignup=0`.

## Alertmanager webhook token

Sign in as an organization admin, add an Alertmanager instance, then choose **Rotate webhook token** in Connected instances. OpsFabric shows the token once. Place it in Alertmanager's secret manager and POST to `/api/webhooks/alertmanager` with `Authorization: Bearer <token>`. Each generated token is associated with one organization and integration instance. Rotating invalidates the previous token for that instance. Protect it as a secret.

The legacy `OPSFABRIC_ALERTMANAGER_TOKEN` environment variable can still protect the default local workspace receiver, but per-organization tokens are preferred. The webhook token does not authenticate general API routes; those use user sessions.

## Production deployment is not supported yet

Before a real customer deployment, replace the prototype API/auth model, add tenant isolation and migrations, move to a supported multi-replica database, introduce secret storage and connector egress controls, configure TLS/SSO/RBAC, implement backups and observability, and pass security and recovery reviews. The chart is a packaging starter, not a production Kubernetes/Helm distribution.
