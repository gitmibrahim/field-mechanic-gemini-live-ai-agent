#!/bin/bash
set -e

echo "🔧 Setting up GCP credentials..."

if ! gcloud auth list | grep -q "ACTIVE"; then
    echo "Logging into Google Cloud..."
    gcloud auth login
fi

read -p "Enter your GCP Project ID: " PROJECT_ID
gcloud config set project $PROJECT_ID

echo "Configuring Docker for Google Container Registry..."
gcloud auth configure-docker

echo ""
echo -e "✅ Setup complete! You can now run: ./infra/scripts/deploy.sh"
