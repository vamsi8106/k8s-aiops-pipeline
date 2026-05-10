# Phase 3 — Helm Chart

Package the Qwen3 inference API as a reusable, parameterised Helm chart deployable across dev, staging, and prod environments.

---

## Why Helm over raw manifests?

Phase 2 used raw YAML manifests — they work but every value is hardcoded. Helm adds:
- **Templates** — `{{ .Values.* }}` placeholders instead of hardcoded values
- **Values files** — one file per environment to override defaults
- **Release management** — install, upgrade, rollback tracked by Helm
- **Reusability** — same chart, different environments, zero duplication

---

## Chart Structure

```
helm/qwen3-backend/
├── Chart.yaml               # chart name, version, description
├── values.yaml              # default values (all knobs in one place)
├── values-dev.yaml          # dev overrides
├── values-prod.yaml         # prod overrides
└── templates/
    ├── _helpers.tpl          # reusable label snippets
    ├── namespace.yaml
    ├── configmap.yaml
    ├── persistentvolume.yaml
    ├── persistentvolumeclaim.yaml
    ├── deployment.yaml
    └── service.yaml
```

---

## Prerequisites

- `helm` installed (`helm version`)
- `kind` installed
- `kubectl` installed
- Image pushed to Docker Hub

---

## Step 1 — Start Docker and create kind cluster

```bash
sudo systemctl start docker

kind create cluster --config k8s/kind-config.yaml

kubectl get nodes
```

Expected output:
```
NAME                  STATUS   ROLES           AGE   VERSION
qwen3-control-plane   Ready    control-plane   30s   v1.x.x
```

---

## Step 2 — Build and push image

```bash
cd backend
docker build -t qwen3-backend .
docker tag qwen3-backend vamsi8106/qwen3-backend:phase-2
docker push vamsi8106/qwen3-backend:phase-2
cd ..
```

---

## Key Commands

### Lint — validate the chart

```bash
helm lint helm/qwen3-backend/
```

### Template — render manifests locally without deploying

```bash
# With default values
helm template qwen3 helm/qwen3-backend/

# With dev overrides
helm template qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-dev.yaml

# With prod overrides
helm template qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-prod.yaml
```

### Install

```bash
# Default (values.yaml)
helm install qwen3 helm/qwen3-backend/

# Dev environment
helm install qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-dev.yaml

# Prod environment
helm install qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-prod.yaml
```

### Upgrade — apply changes to a running release

```bash
helm upgrade qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-dev.yaml
```

### Verify

```bash
# Check release status
helm list

# Check all resources in namespace
kubectl get all -n qwen3

# Watch pods come up (model loads in ~10-15s)
kubectl get pods -n qwen3 -w

# Stream logs to confirm model loaded
kubectl logs -f <pod-name> -n qwen3

# Port-forward service to localhost
kubectl port-forward svc/qwen3-qwen3-backend 8003:8003 -n qwen3

# Health check
curl http://localhost:8003/api/health

# Test inference
curl -X POST http://localhost:8003/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is Kubernetes?"}'
```

### Uninstall

```bash
helm uninstall qwen3
```

---

## Environment Differences

| Setting | Dev | Default | Prod |
|---|---|---|---|
| `replicaCount` | 1 | 1 | 3 |
| `config.logLevel` | DEBUG | INFO | INFO |
| `resources.requests.cpu` | 500m | 1 | 2 |
| `resources.requests.memory` | 1Gi | 2Gi | 4Gi |
| `resources.limits.cpu` | 1 | 2 | 4 |
| `resources.limits.memory` | 2Gi | 4Gi | 8Gi |
| `probes.liveness.initialDelaySeconds` | 40 | 40 | 60 |

---

## How values-dev.yaml works

`values-dev.yaml` only contains the keys you want to override. Helm deep-merges it with `values.yaml` at install time — you never have to repeat unchanged values.

```bash
# This uses values.yaml as base, then overrides with values-dev.yaml
helm install qwen3 helm/qwen3-backend/ -f helm/qwen3-backend/values-dev.yaml
```

---

## What's Next

Phase 4 — provision the cloud infrastructure (VPC, EKS, ECR) with Terraform so we have a real cluster to deploy this chart into.
