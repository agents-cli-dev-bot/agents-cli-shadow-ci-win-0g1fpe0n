#!/bin/bash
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

# See go/bp-teamlink#you-need-access-on-demand-aod-to-a-github-organization-or-team
# This is just a convenience helper to wrap those steps
set -ex

if [ -z "$1" ]; then
  echo "Usage: $0 <version>" >&2
  exit 1
fi

version="$1"
client_dir=$(p4 g4d -f aod-temp)
cd "$client_dir"
blaze --blazerc=/dev/null build //cloud/hybrid/bets/aod:aod
aod="$client_dir/blaze-bin/cloud/hybrid/bets/aod/aod"
"$aod" grants add agents-cli-releasers -- --reason "Publish release $version" --recursive -t 8h
echo "Waiting 60 seconds for AOD propagation..."
sleep 60
"$aod" sync github-acl-repo-writers-google-repo-agents-cli

