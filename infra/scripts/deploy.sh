#!/bin/bash
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}🚀 Field Mechanic Deployment${NC}"

# Validate gcloud
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}❌ gcloud CLI not found. Install from https://cloud.google.com/sdk${NC}"
    exit 1
fi

# Get project ID
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}❌ No GCP project configured. Run: gcloud config set project YOUR_PROJECT_ID${NC}"
    exit 1
fi

REGION=${GCP_REGION:-us-central1}
echo -e "${GREEN}✓ Project: $PROJECT_ID, Region: $REGION${NC}"

# Enable APIs
echo -e "${YELLOW}📦 Enabling Google Cloud APIs...${NC}"
gcloud services enable \
    run.googleapis.com \
    firestore.googleapis.com \
    storage-api.googleapis.com \
    cloudlogging.googleapis.com \
    artifactregistry.googleapis.com \
    aiplatform.googleapis.com

# Build Docker image
echo -e "${YELLOW}🐳 Building Docker image...${NC}"
if ! docker build -t gcr.io/$PROJECT_ID/field-mechanic:latest ./backend; then
    echo -e "${RED}❌ Docker build failed${NC}"
    exit 1
fi

# Configure Docker auth
gcloud auth configure-docker

# Push image
echo -e "${YELLOW}📤 Pushing image to GCR...${NC}"
docker push gcr.io/$PROJECT_ID/field-mechanic:latest

# Prepare Terraform
echo -e "${YELLOW}📝 Creating Terraform configuration...${NC}"
cd infra/terraform
cat > terraform.tfvars <<TFVARS
gcp_project_id = "$PROJECT_ID"
gcp_region     = "$REGION"
docker_image_tag = "latest"
TFVARS

# Deploy
echo -e "${YELLOW}🏗️  Deploying with Terraform...${NC}"
terraform init
terraform plan -out=tfplan
terraform apply tfplan

# Get outputs
SERVICE_URL=$(terraform output -raw cloud_run_service_url)
GCS_BUCKET=$(terraform output -raw gcs_bucket_name)

cd ../..

echo ""
echo -e "${GREEN}✅ Deployment successful!${NC}"
echo ""
echo "Service URL: $SERVICE_URL"
echo "GCS Bucket: gs://$GCS_BUCKET"
echo ""
echo "Test the service: curl $SERVICE_URL/health"
