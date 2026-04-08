#!/bin/bash

# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# Force cleanup script for all test resources
# This script deletes Agent Engines, Cloud SQL instances, Service Accounts, and Vector Search resources

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Starting comprehensive cleanup...${NC}"

# Project configuration
# Use environment variables if set, otherwise use defaults
export PROJECT_IDS="${PROJECT_IDS:-acli-test-dev,acli-test-stg,acli-test-prd}"
export E2E_PROJECT_IDS="${E2E_PROJECT_IDS:-acli-test-dev,acli-test-stg,acli-test-prd}"
export CICD_PROJECT_ID="${CICD_PROJECT_ID:-acli-test-cicd}"

echo -e "${YELLOW}📋 Target projects: ${PROJECT_IDS}${NC}"
echo ""

# Function to run cleanup with retry
run_with_retry() {
    local script_name=$1
    local description=$2
    local max_attempts=5
    local attempt=1

    echo -e "${GREEN}▶ ${description}${NC}"

    while [ $attempt -le $max_attempts ]; do
        echo -e "${YELLOW}  Attempt ${attempt}/${max_attempts}...${NC}"

        if uv run --with google-api-python-client python "tests/cicd/scripts/${script_name}" 2>&1; then
            echo -e "${GREEN}  ✅ Completed successfully${NC}"
            echo ""
            return 0
        else
            exit_code=$?
            echo -e "${RED}  ⚠️  Attempt ${attempt} failed (exit code: ${exit_code})${NC}"

            if [ $attempt -lt $max_attempts ]; then
                # Exponential backoff: 60s, 120s, 180s, 240s
                wait_time=$((60 * attempt))
                echo -e "${YELLOW}  ⏱️  Waiting ${wait_time} seconds before retry (rate limit cooldown)...${NC}"
                sleep $wait_time
            fi

            attempt=$((attempt + 1))
        fi
    done

    echo -e "${RED}  ❌ Failed after ${max_attempts} attempts${NC}"
    echo ""
    return 1
}

# Cleanup operations in sequence
echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  CLEANUP SEQUENCE${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
echo ""

# 1. Delete Agent Engines (most likely to hit rate limits)
run_with_retry "delete_agent_engines.py" "1/7 Deleting Agent Engines"

# 2. Delete Vector Search resources
run_with_retry "delete_vector_search.py" "2/7 Deleting Vector Search resources"

# 3. Delete GKE resources (clusters, firewalls, NATs, routers, subnets, networks)
run_with_retry "delete_gke_resources.py" "3/7 Deleting GKE resources"

# 4. Delete Artifact Registry repositories
run_with_retry "delete_artifact_registries.py" "4/7 Deleting Artifact Registry repos"

# 5. Delete Cloud SQL instances
run_with_retry "delete_cloud_sql_instances.py" "5/7 Deleting Cloud SQL instances"

# 6. Delete logging resources (sinks, linked datasets, log buckets)
run_with_retry "delete_logging_resources.py" "6/7 Deleting logging resources"

# 7. Delete Service Accounts
run_with_retry "delete_service_accounts.py" "7/7 Deleting Service Accounts"

echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ CLEANUP COMPLETE${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
