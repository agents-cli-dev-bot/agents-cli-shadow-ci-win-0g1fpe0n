cicd_runner_project_id = "acli-test-cicd"

region = "europe-west4"

host_connection_name = "git-connection"

repository_name = "eliasecchig-agents-cli"

e2e_test_project_mapping = {
  dev     = "acli-test-dev"
  staging = "acli-test-stg"
  prod    = "acli-test-prd"
}
