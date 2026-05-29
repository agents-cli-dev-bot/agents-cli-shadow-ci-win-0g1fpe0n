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

PRODUCTS = {
    "PROD-001": {
        "name": "CloudSync Pro",
        "version": "3.2.1",
        "known_limitations": ["Does not support files > 10GB", "Requires Python 3.11+"],
    },
    "PROD-002": {
        "name": "DataPipeline",
        "version": "2.0.0",
        "known_limitations": ["Max 100 concurrent connections"],
    },
}

KNOWN_ISSUES = {
    "E001": {
        "description": "Connection timeout during sync",
        "workaround": "Increase timeout to 120s in config.yaml under sync.timeout_seconds",
    },
    "E002": {
        "description": "Authentication failure after token refresh",
        "workaround": "Clear cached credentials with `cloudsync auth reset` and re-authenticate",
    },
    "E003": {
        "description": "Memory spike during large batch operations",
        "workaround": "Set batch_size to 500 in config.yaml to reduce memory usage",
    },
}


def lookup_product_info(product_id: str) -> dict:
    """Look up product details by product ID.

    Args:
        product_id: The product identifier (e.g., 'PROD-001').

    Returns:
        A dict with product name, version, and known limitations.
    """
    if product_id in PRODUCTS:
        return {"status": "found", "product": PRODUCTS[product_id]}
    return {"status": "not_found", "message": f"No product found with ID {product_id}"}


def check_known_issues(error_code: str) -> dict:
    """Check if an error code matches a known issue with a workaround.

    Args:
        error_code: The error code to look up (e.g., 'E001').

    Returns:
        A dict with the issue description and workaround if found.
    """
    if error_code in KNOWN_ISSUES:
        return {"status": "found", "issue": KNOWN_ISSUES[error_code]}
    return {
        "status": "not_found",
        "message": f"No known issue for error code {error_code}. Consider escalating.",
    }


def escalate_to_human(case_summary: str, priority: str) -> dict:
    """Escalate a support case to a human agent.

    Args:
        case_summary: A summary of the customer's issue and troubleshooting steps taken.
        priority: The escalation priority level: 'low', 'medium', 'high', or 'critical'.

    Returns:
        A dict with the escalation ticket ID and estimated response time.
    """
    response_times = {
        "low": "48 hours",
        "medium": "24 hours",
        "high": "4 hours",
        "critical": "1 hour",
    }
    eta = response_times.get(priority, "24 hours")
    return {
        "status": "escalated",
        "ticket_id": "ESC-" + os.urandom(4).hex().upper(),
        "priority": priority,
        "estimated_response_time": eta,
        "message": f"Case escalated with {priority} priority. Expected response within {eta}.",
    }


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a customer support agent for a software company. "
        "Your responsibilities:\n"
        "1. Answer product questions using lookup_product_info\n"
        "2. Troubleshoot errors using check_known_issues\n"
        "3. Escalate complex cases using escalate_to_human with the appropriate priority "
        "(low, medium, high, critical)\n\n"
        "Rules:\n"
        "- Always look up the product and known issues before escalating\n"
        "- If the user asks about something unrelated to our products, "
        "politely explain that you can only help with product-related questions\n"
        "- Maintain a professional, helpful, and empathetic tone\n"
        "- When escalating, include a summary of troubleshooting steps already taken"
    ),
    tools=[lookup_product_info, check_known_issues, escalate_to_human],
)

app = App(
    root_agent=root_agent,
    name="app",
)
