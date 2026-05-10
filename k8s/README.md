# Phase 2 — Local Kubernetes

Run the Qwen3 inference API on a local Kubernetes cluster using kind, before moving to a real cloud cluster in later phases.

---

## Concepts

### Namespace
Logical isolation inside the cluster — like a folder. All our resources (pods, services, config) live in the `qwen3` namespace so they don't interfere with other workloads.

### ConfigMap
Key-value config injected into pods as environment variables. Keeps config out of the Docker image so you can change it without rebuilding.

### PersistentVolume (PV) + PersistentVolumeClaim (PVC)
The model weights (~1GB) live on disk and need to be mounted into the pod.
- **PV** — tells Kubernetes "storage exists at this host path"
- **PVC** — pod says "give me storage from that PV"

### Deployment
Declares desired state: which image to run, how many replicas, what resources to use, which volumes to mount. Kubernetes continuously reconciles actual state to match.

### Liveness Probe
Kubernetes hits `/api/health` periodically. If it fails → restart the pod. Catches hangs and deadlocks.

### Readiness Probe
Kubernetes hits `/api/health` before sending traffic. If it fails → remove the pod from the load balancer. Critical here because the model takes ~10s to load at startup — we don't want traffic until it's ready.

### Resource Requests and Limits
- **requests** — guaranteed resources reserved for the pod
- **limits** — hard cap, pod is killed if it exceeds memory limit

### Pod Anti-Affinity
Tells Kubernetes not to schedule two replicas of our app on the same node. If one node goes down, the other replica on a different node keeps serving traffic.

### Service
Exposes the deployment inside the cluster on a stable DNS name and port. Type `ClusterIP` keeps it internal; we'll add Ingress in Phase 7 to expose it externally.

---

## Folder Structure

```
k8s/
└── base/
    ├── namespace.yaml
    ├── configmap.yaml
    ├── persistentvolume.yaml
    ├── persistentvolumeclaim.yaml
    ├── deployment.yaml
    └── service.yaml
```

---

## Prerequisites

- Docker running
- `kind` installed
- `kubectl` installed
- Qwen3 image pushed to Docker Hub

---

## Step 1 — Start Docker and create a kind cluster

```bash
# Start Docker (if not running)
sudo systemctl start docker

# Create kind cluster with model volume mount
kind create cluster --config k8s/kind-config.yaml

# Verify
kubectl get nodes
```

Expected output:
```
NAME                  STATUS   ROLES           AGE   VERSION
qwen3-control-plane   Ready    control-plane   30s   v1.x.x
```

---

## Step 2 — Build and push image to Docker Hub

```bash
# Build the image
cd backend
docker build -t qwen3-backend .

# Tag and push
docker tag qwen3-backend vamsi8106/qwen3-backend:phase-2
docker push vamsi8106/qwen3-backend:phase-2

cd ..
```

---

## Step 3 — Apply manifests

Apply in order — namespace first, then config, then storage, then the app:

```bash
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/configmap.yaml
kubectl apply -f k8s/base/persistentvolume.yaml
kubectl apply -f k8s/base/persistentvolumeclaim.yaml
kubectl apply -f k8s/base/deployment.yaml
kubectl apply -f k8s/base/service.yaml
```

Or apply everything at once:

```bash
kubectl apply -f k8s/base/
```

---

## Step 4 — Verify

```bash
# Watch pods come up (model loading takes ~10-15s)
kubectl get pods -n qwen3 -w

# Check service
kubectl get svc -n qwen3

# Stream logs to confirm model loaded
kubectl logs -f <pod-name> -n qwen3

# Port-forward to test locally
kubectl port-forward svc/qwen3-backend 8003:8003 -n qwen3

# Hit the API
curl http://localhost:8003/api/health

curl -X POST http://localhost:8003/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is Kubernetes?"}'
```

---

## Step 5 — Teardown

```bash
# Delete all resources
kubectl delete -f k8s/base/

# Delete the kind cluster
kind delete cluster --name qwen3
```

---

## What's Next

Phase 3 — package these manifests into a Helm chart so they are parameterised and reusable across environments.
