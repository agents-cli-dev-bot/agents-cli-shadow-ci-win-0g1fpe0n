# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# CD service account permissions for GitHub Actions workflows:
# - _e2e_shared.yml (called by cd-e2e-deployment-test.yml and cd-e2e-deployment-test-release.yml)
# - cd-e2e-gemini-enterprise-test.yml
# - cd-scheduled-cleanup.yml

# ---------- Project-level IAM ----------

# CD SA needs admin on CICD project (for E2E tests that create infra, grant roles, etc.)
resource "google_project_iam_member" "cd_cicd_admin" {
  project = var.cicd_runner_project_id
  role    = "roles/admin"
  member  = "serviceAccount:${google_service_account.cd.email}"
}

# CD SA needs admin on E2E test projects
resource "google_project_iam_member" "cd_e2e_project_admin" {
  for_each = toset(var.e2e_test_project_ids)

  project = each.key
  role    = "roles/admin"
  member  = "serviceAccount:${google_service_account.cd.email}"
}

# CD SA needs serviceUsageConsumer on E2E test projects so that WIF
# impersonation calls to iamcredentials.googleapis.com succeed when the
# consumer/quota project is a test project (e.g. staging or prod).
resource "google_project_iam_member" "cd_e2e_service_usage_consumer" {
  for_each = toset(var.e2e_test_project_ids)

  project = each.key
  role    = "roles/serviceusage.serviceUsageConsumer"
  member  = "serviceAccount:${google_service_account.cd.email}"
}

# ---------- Self-impersonation ----------

# CD SA needs to create tokens for itself (gcloud auth print-identity-token)
resource "google_service_account_iam_member" "cd_self_token_creator" {
  service_account_id = google_service_account.cd.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.cd.email}"
}

# ---------- Default Compute SA ----------

# Cloud Run source deploy uses Cloud Build, which runs as the default compute SA.
# It needs storage access to read uploaded source archives.
data "google_project" "cicd" {
  project_id = var.cicd_runner_project_id
}

resource "google_project_iam_member" "default_compute_storage" {
  project = var.cicd_runner_project_id
  role    = "roles/storage.objectViewer"
  member  = "serviceAccount:${data.google_project.cicd.number}-compute@developer.gserviceaccount.com"
}

resource "google_project_iam_member" "default_compute_ar_writer" {
  project = var.cicd_runner_project_id
  role    = "roles/artifactregistry.writer"
  member  = "serviceAccount:${data.google_project.cicd.number}-compute@developer.gserviceaccount.com"
}

resource "google_project_iam_member" "default_compute_logging" {
  project = var.cicd_runner_project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${data.google_project.cicd.number}-compute@developer.gserviceaccount.com"
}

# ---------- Storage ----------

# GCS bucket for build logs and wheel caching
resource "google_storage_bucket" "logs_data" {
  name                        = "${var.cicd_runner_project_id}-logs-data"
  location                    = "europe-west4"
  project                     = var.cicd_runner_project_id
  uniform_bucket_level_access = true
  force_destroy               = true
}

# CD SA needs storage admin for wheel upload/download
resource "google_storage_bucket_iam_member" "cd_storage_admin" {
  bucket = google_storage_bucket.logs_data.name
  role   = "roles/storage.admin"
  member = "serviceAccount:${google_service_account.cd.email}"
}
