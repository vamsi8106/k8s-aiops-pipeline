# AWS Prerequisites

Everything you need to set up on AWS before starting Phase 4.

---

## Concepts

### Root User vs IAM User
When you create an AWS account you get a **root user** (your email login). Root has unlimited access to everything — never use it for day-to-day work. Instead you create an **IAM user** with only the permissions needed.

### IAM — Identity and Access Management
How AWS controls who can do what.

- **Users** — a person or program that needs to talk to AWS. You'll create one IAM user for CLI access.
- **Policies** — a list of permissions (what actions are allowed on which resources). Attached to users or roles.
- **Roles** — like a user but assumed by AWS services themselves. EKS and EC2 node groups need roles to manage AWS resources. `eksctl` creates these automatically.
- **Access Keys** — key pair (Access Key ID + Secret Access Key) used by the AWS CLI to authenticate. Like a username/password for programmatic access.

### Core AWS Services Used in This Project

| Service | What it is |
|---|---|
| **IAM** | Access control for all AWS services |
| **VPC** | Virtual Private Cloud — isolated network where EKS lives |
| **ECR** | Elastic Container Registry — private Docker image registry |
| **EKS** | Elastic Kubernetes Service — managed Kubernetes control plane |
| **EC2** | Virtual machines — nodes that run your pods (managed by EKS node groups) |

### What eksctl Creates Automatically
When you run `eksctl create cluster` it provisions:
- VPC with public + private subnets across 2 availability zones
- EKS control plane (managed by AWS)
- IAM role for the cluster
- Node group (EC2 instances) with its own IAM role
- Security groups
- Updates your local kubeconfig so `kubectl` points at the new cluster

You do not need to create any of this manually.

---

## One-Time Setup

### Step 1 — Create an AWS Account

1. Go to [https://aws.amazon.com](https://aws.amazon.com) → **Create an AWS Account**
2. Enter email, password, account name
3. Enter billing info (a card is required — use Free Tier eligible services to avoid charges)
4. Verify your identity
5. Choose **Basic Support (Free)**
6. Sign in to the AWS Console

---

### Step 2 — Create an IAM User

> Never use the root account for CLI or day-to-day work.

1. Go to AWS Console → **IAM** → **Users** → **Create user**
2. Username: `k8s-aiops-admin`
3. Check **Provide user access to the AWS Management Console** → optional
4. Click **Next**
5. Select **Attach policies directly**
6. Search and attach: `AdministratorAccess`
   > Note: AdministratorAccess is used here for learning. In Phase 15 (Security Hardening) we will replace this with least-privilege policies.
7. Click **Next** → **Create user**

---

### Step 3 — Create Access Keys

1. Click on the user `k8s-aiops-admin`
2. Go to **Security credentials** tab
3. Scroll to **Access keys** → **Create access key**
4. Use case: **Command Line Interface (CLI)**
5. Check the confirmation checkbox → **Next**
6. Click **Create access key**
7. **Download the `.csv` file** — you can only see the secret access key once

---

### Step 4 — Install AWS CLI

```bash
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Verify
aws --version
```

Expected output:
```
aws-cli/2.x.x Python/3.x.x Linux/x86_64
```

---

### Step 5 — Install eksctl

```bash
curl --silent --location \
  "https://github.com/eksctl-io/eksctl/releases/latest/download/eksctl_Linux_amd64.tar.gz" \
  | tar xz -C /tmp

sudo mv /tmp/eksctl /usr/local/bin

# Verify
eksctl version
```

---

### Step 6 — Configure AWS CLI

```bash
aws configure
```

Enter the values from the `.csv` you downloaded:

```
AWS Access Key ID:     <Access Key ID from csv>
AWS Secret Access Key: <Secret Access Key from csv>
Default region name:   us-east-1
Default output format: json
```

---

### Step 7 — Verify

```bash
aws sts get-caller-identity
```

Expected output:
```json
{
  "UserId": "AIDA...",
  "Account": "123456789012",
  "Arn": "arn:aws:iam::123456789012:user/k8s-aiops-admin"
}
```

If you see your account ID and username — you are ready for Phase 4.

---

## Free Tier Warning

EKS is **not Free Tier eligible**. The control plane costs ~$0.10/hour (~$2.40/day).
EC2 nodes (t3.medium) cost ~$0.04/hour each.

**Always delete the cluster when not in use:**
```bash
eksctl delete cluster --name qwen3 --region us-east-1
```

---

## What's Next

[Phase 4 — Manual AWS EKS Setup](../eks/README.md)
