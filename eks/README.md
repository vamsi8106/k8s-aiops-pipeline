# Phase 4 — Manual AWS EKS Setup

Deploy the Qwen3 inference API on a real AWS EKS cluster using AWS CLI, eksctl, and Helm.
We do this manually first so you understand every resource before Terraform automates it in Phase 5.

---

## Concepts

### EKS Architecture

```
Your Machine (kubectl)
        ↓
EKS Control Plane  ← managed by AWS (API server, scheduler, etcd)
        ↓            AWS charges $0.10/hr
Node Group (EC2)   ← your virtual machines, pods run here
        ↓            ~$0.04/hr per t3.medium
Your Pods (Qwen3 backend)
```

- **Control Plane** — fully managed by AWS. You never SSH into it.
- **Node Group** — EC2 instances that join the cluster and run pods.
- **eksctl** — CLI that provisions both using a single YAML config file.

---

### ECR — Elastic Container Registry

Private Docker registry inside your AWS account. EKS pulls images from ECR — faster, more secure, no rate limits vs Docker Hub.

```
docker build → docker push → ECR → EKS pulls image on pod start
```

---

### EFS — Elastic File System (Model Storage)

Downloading the model from HuggingFace on every pod start is slow and breaks autoscaling. EFS solves this:

```
Local Machine
     ↓ (one-time upload)
S3 Bucket  (model at rest)
     ↓ (one-time Kubernetes Job)
EFS Filesystem  (shared network storage)
   ↙     ↓     ↘
Pod1   Pod2   Pod3  ← all read from EFS, no re-downloads on scale
```

- **S3** — object storage. Model uploaded once from local machine.
- **EFS** — shared filesystem. Supports `ReadWriteMany` — all pods read simultaneously.
- **Kubernetes Job** — runs once, copies model S3 → EFS, then exits.

---

### IAM Permissions Required

| Resource | Required Policy |
|---|---|
| Node group (EC2) | `AmazonElasticFileSystemClientFullAccess` — to mount EFS |
| eksctl addon | EFS CSI driver needs its own IAM role (created automatically) |

---

### Cost

| Resource | Cost |
|---|---|
| EKS control plane | ~$0.10/hr |
| t3.medium × 2 nodes | ~$0.08/hr |
| EFS (5GB) | ~$0.01/hr |
| S3 (1GB) | ~$0.00/hr |
| **Total** | **~$0.19/hr (~$4.50/day)** |

**Always delete the cluster when not using it.**

---

## Folder Structure

```
eks/
├── README.md
├── cluster-config.yaml          # eksctl cluster definition
├── setup-efs.sh                 # one-time EFS + S3 setup script
└── k8s/
    ├── storageclass.yaml        # EFS CSI storage class
    ├── pv-efs.yaml              # PersistentVolume pointing to EFS
    ├── pvc-efs.yaml             # PersistentVolumeClaim for pods
    └── model-download-job.yaml  # one-time job: copies model S3 → EFS
```

---

## Prerequisites

- AWS CLI configured — `aws sts get-caller-identity` works
- `eksctl` installed — `eksctl version`
- `kubectl` installed — `kubectl version --client`
- `helm` installed — `helm version`
- Docker running

---

## Step 1 — Create ECR Repository

```bash
aws ecr create-repository \
  --repository-name qwen3-backend \
  --region us-east-1
```

Note the `repositoryUri`:
```
080440228465.dkr.ecr.us-east-1.amazonaws.com/qwen3-backend
```

---

## Step 2 — Build and Push Image to ECR

```bash
# Authenticate Docker to ECR
aws ecr get-login-password --region us-east-1 \
  | docker login --username AWS --password-stdin \
    080440228465.dkr.ecr.us-east-1.amazonaws.com

# Build
cd backend
docker build -t qwen3-backend .

# Tag for ECR
docker tag qwen3-backend \
  080440228465.dkr.ecr.us-east-1.amazonaws.com/qwen3-backend:phase-4

# Push
docker push \
  080440228465.dkr.ecr.us-east-1.amazonaws.com/qwen3-backend:phase-4

cd ..
```

---

## Step 3 — Create EKS Cluster

```bash
eksctl create cluster -f eks/cluster-config.yaml
```

Takes **10-15 minutes**. Creates: VPC, subnets, IAM roles, control plane, node group, updates kubeconfig.

Verify:
```bash
kubectl get nodes
```

Expected:
```
NAME                          STATUS   ROLES    AGE   VERSION
ip-192-168-x-x.ec2.internal   Ready    <none>   2m    v1.32.x
ip-192-168-x-x.ec2.internal   Ready    <none>   2m    v1.32.x
```

---

## Step 4 — Configure kubectl

eksctl updates kubeconfig automatically. To update manually:

```bash
aws eks update-kubeconfig --name qwen3-cluster --region us-east-1
kubectl config current-context
```

---

## Step 5 — Set Up EFS and Upload Model to S3

Run the one-time setup script:

```bash
bash eks/setup-efs.sh
```

This script:
1. Creates S3 bucket and uploads model weights (~2-3 min)
2. Installs EFS CSI driver addon on the cluster
3. Creates EFS security group (NFS port 2049 open within VPC)
4. Creates EFS filesystem
5. Creates EFS mount targets in all subnets
6. Patches `eks/k8s/pv-efs.yaml` with the real EFS filesystem ID

> **Note:** The script is idempotent — safe to re-run if it fails midway.

If mount targets need to be created manually (script fails at that step):

```bash
EFS_ID="<your-efs-id>"
EFS_SG_ID="<your-sg-id>"

for SUBNET in <subnet-1> <subnet-2> <subnet-3> <subnet-4>; do
  aws efs create-mount-target \
    --file-system-id $EFS_ID \
    --subnet-id $SUBNET \
    --security-groups $EFS_SG_ID \
    --region us-east-1 2>/dev/null && echo "Created in $SUBNET" || echo "Already exists in $SUBNET"
done

sed -i "s/EFS_ID/${EFS_ID}/g" eks/k8s/pv-efs.yaml
```

Verify mount targets are `available` before proceeding:

```bash
aws efs describe-mount-targets \
  --file-system-id <EFS_ID> \
  --region us-east-1 \
  --query "MountTargets[].{Subnet:SubnetId,State:LifeCycleState}" \
  --output table
```

---

## Step 6 — Add EFS IAM Permission to Node Role

The node group IAM role needs permission to mount EFS:

```bash
NODE_ROLE="eksctl-qwen3-cluster-nodegroup-qwe-NodeInstanceRole-XXXXXXXXXX"

aws iam attach-role-policy \
  --role-name $NODE_ROLE \
  --policy-arn arn:aws:iam::aws:policy/AmazonElasticFileSystemClientFullAccess

echo "EFS policy attached"
```

> **Note:** Find the exact role name with:
> ```bash
> aws iam list-roles --query "Roles[?contains(RoleName,'NodeInstanceRole')].RoleName" --output table
> ```

---

## Step 7 — Apply EFS Kubernetes Resources

```bash
# Storage class
kubectl apply -f eks/k8s/storageclass.yaml

# Create namespace
kubectl create namespace qwen3 --dry-run=client -o yaml | kubectl apply -f -

# PV and PVC
kubectl apply -f eks/k8s/pv-efs.yaml
kubectl apply -f eks/k8s/pvc-efs.yaml

# Run one-time job to copy model from S3 to EFS
kubectl apply -f eks/k8s/model-download-job.yaml

# Watch until Completed
kubectl get pods -n qwen3 -w
```

Wait for `model-download-xxxxx` pod to show `Completed`:
```bash
kubectl logs -f job/model-download -n qwen3
```

Expected output:
```
Downloading model from S3 to EFS...
Download complete.
```

---

## Step 8 — Deploy Helm Chart

```bash
helm upgrade --install qwen3 helm/qwen3-backend/ \
  --set image.repository=080440228465.dkr.ecr.us-east-1.amazonaws.com/qwen3-backend \
  --set image.tag=phase-4 \
  --set persistence.storageClassName=efs-sc
```

If you get `PVC is immutable` error (old PVC exists from Phase 2/3):

```bash
helm uninstall qwen3
kubectl delete pvc qwen3-qwen3-backend-model-pvc -n qwen3 2>/dev/null
kubectl delete pv qwen3-qwen3-backend-model-pv 2>/dev/null

helm upgrade --install qwen3 helm/qwen3-backend/ \
  --set image.repository=080440228465.dkr.ecr.us-east-1.amazonaws.com/qwen3-backend \
  --set image.tag=phase-4 \
  --set persistence.storageClassName=efs-sc
```

---

## Step 9 — Verify

```bash
# Watch pods — wait for 1/1 Running
kubectl get pods -n qwen3 -w

# Stream logs to confirm model loaded from EFS
kubectl logs -f <pod-name> -n qwen3

# Port-forward
kubectl port-forward svc/qwen3-qwen3-backend 8003:8003 -n qwen3

# Health check
curl http://localhost:8003/api/health

# Inference test
curl -X POST http://localhost:8003/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is AWS EKS?"}'
```

---

## Step 10 — Teardown (run in order)

> EFS mount targets must be deleted before the filesystem. EKS cluster must be deleted before VPC.

```bash
# 1. Remove Helm release
helm uninstall qwen3

# 2. Delete Kubernetes resources
kubectl delete -f eks/k8s/ 2>/dev/null || true

# 3. Delete EFS mount targets (required before deleting filesystem)
for MT in $(aws efs describe-mount-targets \
  --file-system-id <EFS_ID> \
  --region us-east-1 \
  --query "MountTargets[].MountTargetId" --output text); do
  aws efs delete-mount-target --mount-target-id $MT --region us-east-1
  echo "Deleted: $MT"
done

# Wait for mount targets to be deleted
sleep 15

# 4. Delete EFS filesystem
aws efs delete-file-system --file-system-id <EFS_ID> --region us-east-1

# 5. Delete EFS security group
aws ec2 delete-security-group --group-id <EFS_SG_ID> --region us-east-1

# 6. Empty and delete S3 bucket
aws s3 rm s3://qwen3-models-080440228465 --recursive
aws s3 rb s3://qwen3-models-080440228465

# 7. Delete EKS cluster (takes 5-10 minutes)
eksctl delete cluster --name qwen3-cluster --region us-east-1

# 8. Delete ECR repository
aws ecr delete-repository \
  --repository-name qwen3-backend \
  --region us-east-1 \
  --force
```

---

## Step 11 — Verify Full Cleanup

```bash
echo "=== EKS ===" && aws eks list-clusters --region us-east-1
echo "=== ECR ===" && aws ecr describe-repositories --region us-east-1
echo "=== EFS ===" && aws efs describe-file-systems --region us-east-1 \
  --query "FileSystems[].{ID:FileSystemId,State:LifeCycleState}" --output table
echo "=== S3 ===" && aws s3 ls | grep qwen3
echo "=== EFS SG ===" && aws ec2 describe-security-groups \
  --filters "Name=group-name,Values=qwen3-efs-sg" \
  --region us-east-1 --query "SecurityGroups[].GroupId" --output text
```

All should return empty / no results.

---

## Lessons Learned

| Issue | Cause | Fix |
|---|---|---|
| Pod CrashLoopBackOff | `transformers 5.8.0` rejects absolute paths without `local_files_only=True` | Updated `model.py` to check if local path exists and pass correct kwargs |
| EFS mount failing | Node IAM role missing `elasticfilesystem:DescribeMountTargets` | Attached `AmazonElasticFileSystemClientFullAccess` to node role |
| `aws efs wait` error | `wait` subcommand removed in newer AWS CLI | Replaced with polling loop |
| PVC immutable error | Old PVC from Phase 2/3 still bound with different storageClass | Uninstalled Helm release, deleted old PVC/PV, reinstalled |
| EFS delete fails | Mount targets must be deleted before filesystem | Delete all mount targets first, wait 15s, then delete filesystem |

---

## What's Next

Phase 5 — automate everything done here (VPC, EKS, ECR, EFS, S3) using Terraform modules.
