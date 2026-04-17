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

# ---------- Docs Cloud Run services ----------
#
# Two services back the docs site:
#   * agents-cli-docs         — production, deployed from main by cd-docs-internal.yml
#   * agents-cli-docs-preview — PR previews, deployed from PR branches by cd-docs-preview.yml
#
# The container image and revision template are managed by `gcloud run deploy
# --source` from the workflows; Terraform only owns service-level settings
# (location, ingress, IAP) and the IAP IAM bindings.

locals {
  docs_region = "us-east1"

  # Members allowed to view the docs sites through IAP. Same set applies to
  # production and preview.
  docs_iap_members = [
    "group:everyone@google.com",
  ]
}

resource "google_cloud_run_v2_service" "docs" {
  project     = local.project_id
  name        = "agents-cli-docs"
  location    = local.docs_region
  ingress     = "INGRESS_TRAFFIC_ALL"
  iap_enabled = true

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }
    containers {
      # Placeholder; real revisions are deployed by cd-docs-internal.yml via
      # `gcloud run deploy --source site/`. ignore_changes below prevents drift.
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      ports {
        container_port = 8080
      }
      resources {
        cpu_idle = true
        limits = {
          cpu    = "1"
          memory = "256Mi"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template,
      traffic,
      client,
      client_version,
      build_config,
    ]
  }

  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "docs_preview" {
  project     = local.project_id
  name        = "agents-cli-docs-preview"
  location    = local.docs_region
  ingress     = "INGRESS_TRAFFIC_ALL"
  iap_enabled = true

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }
    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      ports {
        container_port = 8080
      }
      resources {
        cpu_idle = true
        limits = {
          cpu    = "1"
          memory = "256Mi"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template,
      traffic,
      client,
      client_version,
      build_config,
    ]
  }

  depends_on = [google_project_service.apis]
}

# ---------- IAP access ----------

resource "google_iap_web_cloud_run_service_iam_member" "docs_accessors" {
  for_each = toset(local.docs_iap_members)

  project                = local.project_id
  location               = google_cloud_run_v2_service.docs.location
  cloud_run_service_name = google_cloud_run_v2_service.docs.name
  role                   = "roles/iap.httpsResourceAccessor"
  member                 = each.key
}

resource "google_iap_web_cloud_run_service_iam_member" "docs_preview_accessors" {
  for_each = toset(local.docs_iap_members)

  project                = local.project_id
  location               = google_cloud_run_v2_service.docs_preview.location
  cloud_run_service_name = google_cloud_run_v2_service.docs_preview.name
  role                   = "roles/iap.httpsResourceAccessor"
  member                 = each.key
}
