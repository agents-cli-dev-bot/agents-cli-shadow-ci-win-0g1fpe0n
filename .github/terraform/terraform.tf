terraform {
  backend "gcs" {
    bucket = "agents-cli-test-cicd-u75kiv-terraform"
    prefix = "test-terraform"
  }
}
