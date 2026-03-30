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
    # Workflows from pull requests can use the CI service account.
    # IMPORTANT: This includes changes to the workflow that the user has made
    # in their branch or fork. This must be treated as untrusted input and
    # should not be granted access to any resources other than those needed
    # to complete CI runs.
    "${local.wif_base_principal}:pull_request",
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

resource "google_service_account" "cd" {
  project = local.project_id

  account_id   = "wif-${local.lowercase_repo_name}-cd"
  display_name = "Continuous Deployment for ${local.repo_name}"
}

resource "google_service_account_iam_binding" "cd" {
  service_account_id = google_service_account.cd.name

  role    = "roles/iam.workloadIdentityUser"
  members = [
    # Merges to the main branch can use this service account.
    "${local.wif_base_principal}:push:refs/heads/main",
    # Manual runs for workflows already merged to main can use this service account.
    "${local.wif_base_principal}:workflow_dispatch:refs/heads/main",
  ]
}

resource "google_project_iam_member" "cloudbuild_builder_role" {
  project = local.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = "serviceAccount:agents-cli-test-cicd-u75kiv.iam.gserviceaccount.com"
}

resource "google_project_iam_member" "cloudbuild_logging_role" {
  project = local.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:agents-cli-test-cicd-u75kiv.iam.gserviceaccount.com"
}

resource "google_project_iam_member" "cloudbuild_devconnect_role" {
  project = local.project_id
  role    = "roles/developerconnect.gitProxyReader"
  member  = "serviceAccount:agents-cli-test-cicd-u75kiv.iam.gserviceaccount.com"
}

resource "google_project_iam_member" "user_cloudbuild_editor" {
  project  = local.project_id
  role     = "roles/cloudbuild.builds.editor"
  member   = "agents-cli-team@google.com"
}

resource "google_project_iam_member" "user_devconnect_admin" {
  project  = local.project_id
  role     = "roles/developerconnect.admin"
  member   = "agents-cli-team@google.com"
}

resource "google_project_iam_member" "user_secretmanager_admin" {
  project  = local.project_id
  role     = "roles/secretmanager.admin"
  member   = "agents-cli-team@google.com"
}