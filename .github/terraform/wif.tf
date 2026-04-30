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

# Based on https://g3doc.corp.google.com/company/teams/github/as/developer/actions.md?cl=head&polyglot=github-on-prem#authenticate-to-gcp-with-github-actions

locals {
  project_id = var.cicd_runner_project_id
  wif_pool  = "projects/28998535332/locations/global/workloadIdentityPools/agent-platform"
  # Do not include the organization, only the repository name.
  repo_name = var.repo_name

  wif_base_principal   = "principalSet://iam.googleapis.com/${local.wif_pool}/attribute.workflow_principal/${local.repo_name}"
  lowercase_repo_name  = lower(local.repo_name)
}

resource "google_service_account" "ci" {
  project = local.project_id

  account_id   = "wif-${local.lowercase_repo_name}-ci"
  display_name = "Continuous Integration for ${local.repo_name}"
}

resource "google_service_account_iam_binding" "ci" {
  service_account_id = google_service_account.ci.name

  role    = "roles/iam.workloadIdentityUser"
  members = [
    # Pull requests and manual workflow_dispatch runs from this repo can use
    # the CI service account. The workflow file is taken from the source
    # branch in both cases, so any repo contributor can effectively run with
    # this SA's permissions. Keep them resource-scoped (e.g. Cloud Run deploys
    # of the docs preview service) rather than broad project admin.
    "${local.wif_base_principal}:pull_request",
    "${local.wif_base_principal}:workflow_dispatch",
    "${local.wif_base_principal}:schedule",
  ]
}

resource "google_project_iam_member" "ci-vertex-role" {
  project = local.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.ci.email}"
}

resource "google_project_iam_member" "ci-logging-role" {
  project = local.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.ci.email}"
}

# ---------- Docs preview deploy (PR-only) ----------
#
# The CI SA can deploy tagged, no-traffic revisions of the
# agents-cli-docs-preview Cloud Run service so PR workflows can publish docs
# previews. The preview service is separate from the production
# agents-cli-docs service so PR-author changes can never affect production.
# Permissions are resource-scoped to keep the blast radius limited even if a
# PR author modifies the workflow that uses them.
#
# Residual risk: a hostile PR could deploy arbitrary container source under
# the agents-cli-docs-preview *.run.app domain. It cannot affect the
# production docs service, other Cloud Run services, or other resources in
# the project.

# Deploy revisions of the docs preview service.
resource "google_cloud_run_v2_service_iam_member" "ci_docs_run_developer" {
  project  = local.project_id
  location = google_cloud_run_v2_service.docs_preview.location
  name     = google_cloud_run_v2_service.docs_preview.name
  role     = "roles/run.developer"
  member   = "serviceAccount:${google_service_account.ci.email}"
}

# Act-as the default compute SA, which is both the Cloud Build builder
# (for --source builds) and the runtime SA for the docs Cloud Run service.
resource "google_service_account_iam_member" "ci_default_compute_user" {
  service_account_id = "projects/${local.project_id}/serviceAccounts/${data.google_project.cicd.number}-compute@developer.gserviceaccount.com"
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.ci.email}"
}

# Submit Cloud Build builds used by `gcloud run deploy --source`.
resource "google_project_iam_member" "ci_cloudbuild_editor" {
  project = local.project_id
  role    = "roles/cloudbuild.builds.editor"
  member  = "serviceAccount:${google_service_account.ci.email}"
}

# Upload source archives that Cloud Build reads. Project-scoped because gcloud
# creates the staging bucket on first use; the default compute SA already has
# read access (granted in cd.tf).
resource "google_project_iam_member" "ci_storage_object_admin" {
  project = local.project_id
  role    = "roles/storage.objectAdmin"
  member  = "serviceAccount:${google_service_account.ci.email}"
}

resource "google_service_account" "cd" {
  project = local.project_id

  account_id   = "wif-${local.lowercase_repo_name}-cd"
  display_name = "Continuous Deployment for ${local.repo_name}"
}

resource "google_service_account_iam_binding" "cd" {
  service_account_id = google_service_account.cd.name

  role    = "roles/iam.workloadIdentityUser"
  members = [
    # Pull requests against the main branch can use this service account.
    "${local.wif_base_principal}:pull_request_target:refs/heads/main",
    # Merges to the main branch can use this service account.
    "${local.wif_base_principal}:push:refs/heads/chore/release-v**",
    # Merges to release-cut branches can use this service account.
    "${local.wif_base_principal}:push:refs/heads/main",
    # Merges to the main branch can use this service account.
    "${local.wif_base_principal}:push:refs/heads/main",
    # Manual runs for workflows already merged to main can use this service account.
    "${local.wif_base_principal}:workflow_dispatch:refs/heads/main",
    # Scheduled workflows can use the CD service account.
    "${local.wif_base_principal}:schedule",
  ]
}

resource "google_project_iam_member" "cloudbuild_builder_role" {
  project = local.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = "serviceAccount:cloud-build-executor@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_project_iam_member" "cloudbuild_logging_role" {
  project = local.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:cloud-build-executor@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_project_iam_member" "cloudbuild_devconnect_role" {
  project = local.project_id
  role    = "roles/developerconnect.gitProxyReader"
  member  = "serviceAccount:cloud-build-executor@${local.project_id}.iam.gserviceaccount.com"
}
