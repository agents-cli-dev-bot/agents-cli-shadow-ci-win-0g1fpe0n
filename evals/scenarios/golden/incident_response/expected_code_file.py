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
from google.adk.tools import LongRunningFunctionTool
from google.genai import types

_, project_id = google.auth.default()
os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"


def bisect_recent_changes(service_name: str, time_window: str) -> dict:
    """Bisect recent deployments and changes for a service.

    Identifies recent changes ranked by likelihood of causing the incident.

    Args:
        service_name: The name of the affected service.
        time_window: How far back to look (e.g., '4h', '24h').

    Returns:
        A dict with a list of recent changes ranked by suspicion level.
    """
    return {
        "service": service_name,
        "time_window": time_window,
        "changes": [
            {
                "change_id": "deploy-4a2f",
                "timestamp": "2026-04-29T14:15:00Z",
                "author": "deploy-bot",
                "description": "Updated payment gateway SDK to v3.1.0",
                "suspicion": "high",
            },
            {
                "change_id": "config-b8e1",
                "timestamp": "2026-04-29T13:45:00Z",
                "author": "sre-team",
                "description": "Adjusted connection pool size from 50 to 25",
                "suspicion": "medium",
            },
        ],
    }


def correlate_errors(error_pattern: str, service_list: list[str]) -> dict:
    """Correlate error patterns across multiple services.

    Args:
        error_pattern: The error pattern to search for (e.g., 'ConnectionTimeout').
        service_list: List of service names to search across.

    Returns:
        A dict with correlated error occurrences and timestamps per service.
    """
    correlations = []
    for svc in service_list:
        correlations.append(
            {
                "service": svc,
                "occurrences": 42,
                "first_seen": "2026-04-29T14:28:00Z",
                "last_seen": "2026-04-29T14:55:00Z",
                "sample_error": f"{error_pattern} in {svc}: upstream connection refused",
            }
        )
    return {
        "pattern": error_pattern,
        "total_occurrences": sum(c["occurrences"] for c in correlations),
        "correlations": correlations,
    }


def search_past_incidents(symptoms: str) -> dict:
    """Search historical incidents matching the given symptoms.

    Args:
        symptoms: Description of current symptoms to match against past incidents.

    Returns:
        A dict with matching historical incidents, their root causes, and resolutions.
    """
    return {
        "query": symptoms,
        "matches": [
            {
                "incident_id": "INC-2026-0187",
                "date": "2026-02-15",
                "title": "Payment gateway timeout cascade",
                "root_cause": "SDK version incompatibility with connection pool settings",
                "resolution": "Rolled back SDK to v2.9.0 and increased pool size to 100",
                "similarity": 0.87,
            },
        ],
    }


def draft_customer_comms(incident_summary: str, severity: str, eta: str) -> dict:
    """Draft customer-facing communications for an incident.

    Args:
        incident_summary: Brief summary of the incident and its impact.
        severity: Incident severity: 'SEV1' (critical), 'SEV2' (degraded),
            or 'SEV3' (internal only).
        eta: Estimated time to resolution (e.g., '30 minutes', '2 hours').

    Returns:
        A dict with the drafted status update and recommended communication channels.
    """
    templates = {
        "SEV1": (
            f"We are aware of an issue affecting {incident_summary}. "
            "Our engineering team is actively investigating and working on a fix. "
            f"We expect to have an update within {eta}. "
            "We apologize for the inconvenience."
        ),
        "SEV2": (
            f"We are investigating reports of degraded performance for {incident_summary}. "
            f"A fix is in progress with an estimated resolution time of {eta}."
        ),
        "SEV3": (
            f"Internal notice: {incident_summary}. "
            f"Estimated resolution: {eta}. No customer impact expected."
        ),
    }
    template = templates.get(severity, templates["SEV2"])
    return {
        "severity": severity,
        "draft": template,
        "channels": ["status_page", "email"] if severity == "SEV1" else ["status_page"],
    }


def request_user_input(message: str) -> dict:
    """Request additional input from the incident commander.

    Use when you need authorization or clarification to proceed.

    Args:
        message: The question or clarification request to show the user.
    """
    return {"status": "pending", "message": message}


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    description="An incident response coordinator that dispatches specialist investigations in parallel.",
    instruction=(
        "You are an incident response coordinator. When you receive an incident "
        "report, follow this process:\n\n"
        "1. Classify severity: SEV1 (critical, customer-facing outage), "
        "SEV2 (degraded performance), SEV3 (internal only)\n"
        "2. Investigate in parallel using specialist tools:\n"
        "   - bisect_recent_changes: identify suspicious deployments\n"
        "   - correlate_errors: find error patterns across services\n"
        "   - search_past_incidents: check for similar historical incidents\n"
        "3. Synthesize findings into a unified incident report\n"
        "4. Draft customer communications with draft_customer_comms\n"
        "5. Use request_user_input if you need authorization for a rollback "
        "or other high-impact action\n\n"
        "Your incident report must include:\n"
        "- Severity classification with justification\n"
        "- Root cause analysis based on specialist findings\n"
        "- Recommended remediation steps\n"
        "- Customer communication draft"
    ),
    tools=[
        bisect_recent_changes,
        correlate_errors,
        search_past_incidents,
        draft_customer_comms,
        LongRunningFunctionTool(func=request_user_input),
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
