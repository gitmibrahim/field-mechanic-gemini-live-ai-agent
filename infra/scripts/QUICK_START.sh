#!/bin/bash
set -e

echo "🚀 Field Mechanic - Quick Start"
echo "================================"
echo ""

# Step 1: GCP Setup
echo "📋 Step 1: Setting up GCP..."
./infra/scripts/setup_gcp.sh

# Step 2: Deploy
echo ""
echo "🏗️ Step 2: Deploying to Cloud..."
./infra/scripts/deploy.sh

# Step 3: Get outputs
cd infra/terraform
SERVICE_URL=$(terraform output -raw cloud_run_service_url)
cd ../..

echo ""
echo "✅ Deployment Complete!"
echo ""
echo "Service URL: $SERVICE_URL"
echo ""
echo "Next steps:"
echo "1. Frontend (local dev): cd frontend && npm install && npm start"
echo "2. Test: curl $SERVICE_URL/health"
echo "3. Record demo: Point camera at engine bay and start repair session"
echo ""
echo "🎥 Demo Video Tips:"
echo "   - Show Cloud Logging dashboard for real-time metrics"
echo "   - Interrupt agent mid-sentence to show < 500ms response"
echo "   - Save session to show Firestore + GCS integration"
echo ""

