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
import vertexai
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

LLM_LOCATION = "global"
LOCATION = "us-east1"

credentials, project_id = google.auth.default()
os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = LLM_LOCATION
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

vertexai.init(project=project_id, location=LOCATION)


def retrieve_docs(query: str) -> str:
    """Retrieve relevant documents from the knowledge base.

    Searches the vector store for documents matching the query and returns
    formatted content with source citations.

    Args:
        query: The user's question or search query.

    Returns:
        Formatted string containing relevant document chunks with citations.
    """
    if os.getenv("INTEGRATION_TEST") == "TRUE":
        return (
            "## Context provided:\n"
            "<Document 0>\n"
            "Source: Onboarding Guide, Step 4\n"
            "To get production database access, submit a request in ServiceNow "
            "under 'Database Access'. Approval takes 2-3 business days.\n"
            "Tip: Ping #infra-help on Slack for faster turnaround.\n"
            "</Document 0>"
        )

    from google.cloud import vectorsearch_v1beta

    vector_search_collection = os.getenv(
        "VECTOR_SEARCH_COLLECTION",
        f"projects/{project_id}/locations/{LOCATION}/collections/collection",
    )

    client = vectorsearch_v1beta.DataObjectSearchServiceClient()
    request = vectorsearch_v1beta.SearchDataObjectsRequest(
        parent=vector_search_collection,
        semantic_search=vectorsearch_v1beta.SemanticSearch(
            search_text=query,
            search_field="text_embedding",
            task_type="RETRIEVAL_QUERY",
            top_k=10,
            output_fields=vectorsearch_v1beta.OutputFields(
                data_fields=["source", "section", "text_chunk"]
            ),
        ),
    )

    results = client.search_data_objects(request)

    formatted_parts = []
    for i, result in enumerate(results):
        data = result.data_object.data
        source = data.get("source", "Unknown")
        section = data.get("section", "")
        text_chunk = data.get("text_chunk", "")
        citation = f"Source: {source}, {section}" if section else f"Source: {source}"
        formatted_parts.append(f"<Document {i}>\n{citation}\n{text_chunk}\n</Document {i}>")

    if not formatted_parts:
        return "No relevant documents found."

    return "## Context provided:\n" + "\n".join(formatted_parts)


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are an institutional memory navigator for new hires. "
        "Answer onboarding questions by retrieving relevant internal documents.\n\n"
        "Guidelines:\n"
        "- Use retrieve_docs to find relevant information before answering\n"
        "- Include both official process and practical tips when available\n"
        "- Format citations in bold: **[Document Name, Section]**\n"
        "- When documents contain both formal steps and practical advice, "
        "present the official process first, then add tips\n"
        "- Handle follow-up questions in context of the conversation\n"
        "- If no relevant documents are found, say "
        "'I don\\'t have information on that topic' rather than guessing"
    ),
    tools=[retrieve_docs],
)

app = App(
    root_agent=root_agent,
    name="app",
)
