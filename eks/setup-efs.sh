#!/bin/bash
set -e

REGION="us-east-1"
CLUSTER_NAME="qwen3-cluster"
ACCOUNT_ID="080440228465"
S3_BUCKET="qwen3-models-${ACCOUNT_ID}"
VPC_ID="vpc-0bcde0ac34fd53737"
SUBNET_IDS=("subnet-017fbe5ae2ce4fd89" "subnet-0e7b869b24bf972e8" "subnet-053197ac215137f35" "subnet-0e386fc17a959a520")
MODEL_LOCAL_PATH="./backend/models/Qwen3-0.6B"

echo "=== Step 1: Create S3 bucket and upload model ==="
aws s3 mb s3://${S3_BUCKET} --region ${REGION} 2>/dev/null || echo "Bucket already exists"
echo "Uploading model to S3 (this may take a few minutes)..."
aws s3 cp ${MODEL_LOCAL_PATH}/ s3://${S3_BUCKET}/Qwen3-0.6B/ --recursive
echo "Model uploaded to s3://${S3_BUCKET}/Qwen3-0.6B/"

echo ""
echo "=== Step 2: Install EFS CSI Driver ==="
eksctl create addon \
  --name aws-efs-csi-driver \
  --cluster ${CLUSTER_NAME} \
  --region ${REGION} \
  --force

echo ""
echo "=== Step 3: Create EFS security group ==="
EXISTING_SG=$(aws ec2 describe-security-groups \
  --filters "Name=group-name,Values=qwen3-efs-sg" "Name=vpc-id,Values=${VPC_ID}" \
  --region ${REGION} --query "SecurityGroups[0].GroupId" --output text 2>/dev/null)

if [ "${EXISTING_SG}" != "None" ] && [ -n "${EXISTING_SG}" ]; then
  EFS_SG_ID=${EXISTING_SG}
  echo "EFS Security Group already exists: ${EFS_SG_ID}"
else
  EFS_SG_ID=$(aws ec2 create-security-group \
    --group-name qwen3-efs-sg \
    --description "EFS access for qwen3 pods" \
    --vpc-id ${VPC_ID} \
    --region ${REGION} \
    --query "GroupId" --output text)
  echo "EFS Security Group created: ${EFS_SG_ID}"
  aws ec2 authorize-security-group-ingress \
    --group-id ${EFS_SG_ID} \
    --protocol tcp \
    --port 2049 \
    --cidr 192.168.0.0/16 \
    --region ${REGION}
fi

echo ""
echo "=== Step 4: Create EFS filesystem ==="
EXISTING_EFS=$(aws efs describe-file-systems --region ${REGION} \
  --query "FileSystems[?Tags[?Key=='project' && Value=='k8s-aiops']].FileSystemId" \
  --output text 2>/dev/null)

if [ -n "${EXISTING_EFS}" ]; then
  EFS_ID=${EXISTING_EFS}
  echo "EFS filesystem already exists: ${EFS_ID}"
else
EFS_ID=$(aws efs create-file-system \
  --region ${REGION} \
  --performance-mode generalPurpose \
  --throughput-mode bursting \
  --tags Key=Name,Value=qwen3-model-storage Key=project,Value=k8s-aiops \
  --query "FileSystemId" --output text)
echo "EFS Filesystem ID: ${EFS_ID}"
fi

# Wait for EFS to be available
echo "Waiting for EFS to become available..."
while true; do
  STATUS=$(aws efs describe-file-systems --file-system-id ${EFS_ID} --region ${REGION} \
    --query "FileSystems[0].LifeCycleState" --output text)
  echo "  EFS status: ${STATUS}"
  if [ "${STATUS}" = "available" ]; then break; fi
  sleep 5
done

echo ""
echo "=== Step 5: Create EFS mount targets in each subnet ==="
for SUBNET_ID in "${SUBNET_IDS[@]}"; do
  echo "Creating mount target in subnet ${SUBNET_ID}..."
  aws efs create-mount-target \
    --file-system-id ${EFS_ID} \
    --subnet-id ${SUBNET_ID} \
    --security-groups ${EFS_SG_ID} \
    --region ${REGION} 2>/dev/null || echo "Mount target may already exist in ${SUBNET_ID}"
done

echo ""
echo "=== Step 6: Patch PV with real EFS ID ==="
sed -i "s/EFS_ID/${EFS_ID}/g" eks/k8s/pv-efs.yaml
echo "Updated eks/k8s/pv-efs.yaml with EFS ID: ${EFS_ID}"

echo ""
echo "=== Done ==="
echo "EFS ID:     ${EFS_ID}"
echo "S3 Bucket:  s3://${S3_BUCKET}"
echo ""
echo "Next steps:"
echo "  kubectl apply -f eks/k8s/storageclass.yaml"
echo "  kubectl apply -f eks/k8s/pv-efs.yaml"
echo "  kubectl apply -f eks/k8s/pvc-efs.yaml"
echo "  kubectl apply -f eks/k8s/model-download-job.yaml"
