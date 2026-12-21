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

## Alertmanager webhook token

Create the secret out of band. Do not commit token values to a values file:

```sh
kubectl create secret generic opsfabric-alertmanager \
  --from-literal=token='replace-with-a-long-random-token'
helm upgrade --install opsfabric ./deploy/helm/opsfabric \
  --set alertmanager.tokenSecretName=opsfabric-alertmanager
```

Configure Alertmanager to POST its webhook JSON to `/api/webhooks/alertmanager` with `Authorization: Bearer <token>`. The receiver is the only route protected by this token. All other API routes are unauthenticated in this build. Do not expose this starter publicly or on a shared tenant network.

## Production deployment is not supported yet

Before a real customer deployment, replace the prototype API/auth model, add tenant isolation and migrations, move to a supported multi-replica database, introduce secret storage and connector egress controls, configure TLS/SSO/RBAC, implement backups and observability, and pass security and recovery reviews. The chart is a packaging starter, not a production Kubernetes/Helm distribution.
