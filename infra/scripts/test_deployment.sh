#!/bin/bash
set -e

PROJECT_ID=$(gcloud config get-value project)
cd infra/terraform
SERVICE_URL=$(terraform output -raw cloud_run_service_url)
cd ../..

echo "Testing deployment at $SERVICE_URL..."

# Test health endpoint
if curl -s "$SERVICE_URL/health" | grep -q "ok"; then
    echo "✅ Service is running"
else
    echo "⚠️ Service health check failed (may be starting up)"
    exit 1
fi

echo "✅ Deployment test passed"
