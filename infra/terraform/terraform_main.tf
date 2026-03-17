# ============================================================================
# Field Mechanic - Terraform Configuration
# ============================================================================

terraform {
  required_version = ">= 1.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

# ============================================================================
# Enable Required APIs
# ============================================================================

locals {
  required_apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "firestore.googleapis.com",
    "aiplatform.googleapis.com",
    "storage.googleapis.com",
    "logging.googleapis.com",
    "speech.googleapis.com",
  ]
}

resource "google_project_service" "required_apis" {
  for_each = toset(local.required_apis)

  project            = var.gcp_project_id
  service            = each.value
  disable_on_destroy = false
}

# ============================================================================
# Service Account
# ============================================================================

resource "google_service_account" "cloud_run" {
  account_id   = "field-mechanic-run"
  display_name = "Field Mechanic Cloud Run Service Account"

  depends_on = [google_project_service.required_apis]
}

# ============================================================================
# IAM Permissions
# ============================================================================

resource "google_project_iam_member" "cloud_run_firestore" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.cloud_run.email}"
}

resource "google_project_iam_member" "cloud_run_gcs" {
  project = var.gcp_project_id
  role    = "roles/storage.objectAdmin"
  member  = "serviceAccount:${google_service_account.cloud_run.email}"
}

resource "google_project_iam_member" "cloud_run_logging" {
  project = var.gcp_project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.cloud_run.email}"
}

resource "google_project_iam_member" "cloud_run_vertex_ai" {
  project = var.gcp_project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.cloud_run.email}"
}

# ============================================================================
# Firestore
# ============================================================================

resource "google_firestore_database" "repair_sessions" {
  project         = var.gcp_project_id
  name            = "repair-sessions"
  location_id     = var.firestore_region
  type            = "FIRESTORE_NATIVE"
  deletion_policy = "DELETE"

  depends_on = [google_project_service.required_apis]
}

# ============================================================================
# GCS Bucket for Car Manuals
# ============================================================================

resource "random_id" "bucket_suffix" {
  byte_length = 4
}

resource "google_storage_bucket" "car_manuals" {
  project                     = var.gcp_project_id
  name                        = "${var.gcp_project_id}-car-manuals-${random_id.bucket_suffix.hex}"
  location                    = var.gcp_region
  force_destroy               = true
  uniform_bucket_level_access = true

  depends_on = [google_project_service.required_apis]
}

resource "google_storage_bucket_iam_member" "cloud_run_gcs_admin" {
  bucket = google_storage_bucket.car_manuals.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.cloud_run.email}"
}

# ============================================================================
# Artifact Registry
# ============================================================================

resource "google_artifact_registry_repository" "cloud_run_repo" {
  project       = var.gcp_project_id
  location      = var.gcp_region
  repository_id = var.artifact_registry_repo
  format        = "DOCKER"

  depends_on = [google_project_service.required_apis]
}

# ============================================================================
# Cloud Run Service
# ============================================================================

resource "google_cloud_run_v2_service" "field_mechanic_backend" {
  name     = "field-mechanic-backend"
  location = var.gcp_region
  project  = var.gcp_project_id

  template {
    service_account = google_service_account.cloud_run.email
    timeout         = "3600s"

    containers {
      image = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project_id}/${var.artifact_registry_repo}/field-mechanic:${var.docker_image_tag}"

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          memory = "512Mi"
          cpu    = "1"
        }
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.gcp_project_id
      }

      env {
        name  = "GCP_REGION"
        value = var.gcp_region
      }

      env {
        name  = "FIRESTORE_DB_ID"
        value = google_firestore_database.repair_sessions.name
      }

      env {
        name  = "GCS_BUCKET_NAME"
        value = google_storage_bucket.car_manuals.name
      }

      env {
        name  = "GEMINI_MODEL_ID"
        value = "gemini-2.0-flash"
      }

      env {
        name  = "LOG_LEVEL"
        value = "INFO"
      }
    }
  }

  traffic {
    percent = 100
    type    = "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST"
  }

  depends_on = [
    google_artifact_registry_repository.cloud_run_repo,
    google_firestore_database.repair_sessions,
    google_storage_bucket.car_manuals,
    google_project_service.required_apis,
  ]
}

# ============================================================================
# Public Access
# ============================================================================

resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.field_mechanic_backend.location
  name     = google_cloud_run_v2_service.field_mechanic_backend.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# ============================================================================
# Outputs
# ============================================================================

output "cloud_run_service_url" {
  value = google_cloud_run_v2_service.field_mechanic_backend.uri
}

output "gcs_bucket_name" {
  value = google_storage_bucket.car_manuals.name
}

output "firestore_database_id" {
  value = google_firestore_database.repair_sessions.name
}

output "artifact_registry_repo_url" {
  value = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project_id}/${var.artifact_registry_repo}"
}
