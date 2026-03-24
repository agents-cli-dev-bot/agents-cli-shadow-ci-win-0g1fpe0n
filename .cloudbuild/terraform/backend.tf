terraform {
  backend "gcs" {
    bucket = "acli-test-cicd-terraform-state"
    prefix = "cloudbuild"
  }
}
