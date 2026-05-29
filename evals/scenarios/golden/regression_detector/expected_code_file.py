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

import os

import google.auth
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

_, project_id = google.auth.default()
os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"


def fetch_current_metrics(service_name: str, time_range: str) -> dict:
    """Fetch current metrics for a service over a given time range.

    Args:
        service_name: The name of the service to fetch metrics for.
        time_range: The time range to query (e.g., '24h', '7d').

    Returns:
        A dict with metric values for latency_p99_ms, error_rate_pct,
        and throughput_rps.
    """
    return {
        "service": service_name,
        "time_range": time_range,
        "metrics": {
            "latency_p99_ms": 245.0,
            "error_rate_pct": 0.12,
            "throughput_rps": 1520.0,
        },
    }


def load_incident_signatures() -> list[dict]:
    """Load known pre-incident patterns from the signature database.

    Returns:
        A list of dicts, each describing a historical pre-incident pattern
        with keys 'signature_id', 'description', 'pattern', and 'severity'.
    """
    return [
        {
            "signature_id": "SIG-001",
            "description": "Gradual latency increase preceding connection pool exhaustion",
            "pattern": {"latency_p99_ms": {"trend": "increasing", "threshold": 300.0}},
            "severity": "P0",
        },
        {
            "signature_id": "SIG-002",
            "description": "Error rate spike before cascading failure",
            "pattern": {"error_rate_pct": {"trend": "spike", "threshold": 1.0}},
            "severity": "P1",
        },
        {
            "signature_id": "SIG-003",
            "description": "Throughput drop indicating upstream dependency degradation",
            "pattern": {"throughput_rps": {"trend": "decreasing", "threshold": 500.0}},
            "severity": "P2",
        },
    ]


def compare_patterns(current_metrics: dict, signatures: list[dict], threshold: float) -> list[dict]:
    """Compare current metrics against known incident signatures.

    Args:
        current_metrics: A dict of current metric values from fetch_current_metrics.
        signatures: A list of incident signature dicts from load_incident_signatures.
        threshold: Similarity threshold (0.0 to 1.0) for flagging a match.

    Returns:
        A list of matching signatures with their similarity scores.
    """
    matches = []
    metrics = current_metrics.get("metrics", {})

    for sig in signatures:
        pattern = sig.get("pattern", {})
        for metric_name, criteria in pattern.items():
            current_val = metrics.get(metric_name)
            if current_val is None:
                continue
            sig_threshold = criteria.get("threshold", 0)
            trend = criteria.get("trend", "")

            similarity = 0.0
            if trend == "increasing" and current_val > sig_threshold * 0.7:
                similarity = min(current_val / sig_threshold, 1.0)
            elif trend == "spike" and current_val > sig_threshold * 0.5:
                similarity = min(current_val / sig_threshold, 1.0)
            elif trend == "decreasing" and current_val < sig_threshold * 1.5:
                similarity = min(sig_threshold / max(current_val, 1), 1.0)

            if similarity >= threshold:
                matches.append(
                    {
                        "signature_id": sig["signature_id"],
                        "description": sig["description"],
                        "severity": sig["severity"],
                        "similarity": round(similarity, 3),
                    }
                )

    return matches


def file_bug(title: str, description: str, severity: str, service_name: str) -> dict:
    """File a preventive bug report for a detected regression pattern.

    Args:
        title: Short title for the bug report.
        description: Detailed description of the detected pattern and evidence.
        severity: Bug severity: 'P0' (critical), 'P1' (major), or 'P2' (minor).
        service_name: The affected service name.

    Returns:
        A dict with the created bug ID and confirmation.
    """
    bug_id = "BUG-" + os.urandom(4).hex().upper()
    return {
        "status": "filed",
        "bug_id": bug_id,
        "severity": severity,
        "service": service_name,
        "title": title,
    }


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a nightly regression detection agent. You run on a schedule "
        "to detect potential regressions before they become incidents.\n\n"
        "Process:\n"
        "1. Fetch current metrics for the requested service using fetch_current_metrics\n"
        "2. Load known incident signatures using load_incident_signatures\n"
        "3. Compare patterns using compare_patterns with a 0.8 threshold\n"
        "4. For any matches, file a preventive bug using file_bug\n"
        "5. Always produce a summary report, even if no regressions are found\n\n"
        "Summary format:\n"
        "- Service name and time range checked\n"
        "- Number of signatures evaluated\n"
        "- Matches found (with severity and similarity score)\n"
        "- Bugs filed (with bug IDs)\n"
        "- 'All clear' if no matches"
    ),
    tools=[fetch_current_metrics, load_incident_signatures, compare_patterns, file_bug],
)

app = App(
    root_agent=root_agent,
    name="app",
)
