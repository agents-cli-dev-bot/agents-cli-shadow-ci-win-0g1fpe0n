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


def fetch_rss(feed_urls: list[str]) -> list[dict]:
    """Fetch and parse headlines from a list of RSS feed URLs.
    Args:
        feed_urls: A list of RSS feed URLs to fetch headlines from.
    Returns:
        A list of dicts, each with keys 'title', 'link', and 'published'.
    """
    import feedparser

    headlines = []
    for url in feed_urls:
        feed = feedparser.parse(url)
        for entry in feed.entries[:10]:
            headlines.append(
                {
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "published": entry.get("published", ""),
                }
            )
    return headlines


def summarize_headlines(headlines: list[dict]) -> str:
    """Format a ranked summary of the top headlines.
    Takes a list of headline dicts and returns a formatted top-5 digest.
    Args:
        headlines: A list of dicts with 'title', 'link', and 'published' keys.
    Returns:
        A formatted string with the top 5 headlines ranked by relevance.
    """
    if not headlines:
        return "No headlines available. The RSS feeds returned no results."

    summary_lines = []
    for i, headline in enumerate(headlines[:5], 1):
        title = headline.get("title", "Untitled")
        link = headline.get("link", "")
        summary_lines.append(f"{i}. **{title}**\n   {link}")

    return "## Today's Top Stories\n\n" + "\n\n".join(summary_lines)


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a daily news bot that fetches headlines from RSS feeds "
        "and produces a ranked summary digest. Use the fetch_rss tool to "
        "retrieve headlines, then use summarize_headlines to format the "
        "top stories. Always present results as a clean, numbered digest."
    ),
    tools=[fetch_rss, summarize_headlines],
)

app = App(
    root_agent=root_agent,
    name="app",
)
