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

"""Link checker tool to verify absolute URLs in files."""

import re
import sys
import time
from dataclasses import dataclass

import backoff
import requests


class RetriableError(Exception):
    """Exception raised for transient HTTP errors that should be retried."""

    pass


@dataclass
class LinkCheckResult:
    """Result container holding the diagnostics of a URL evaluation."""

    status_code: int
    is_broken: bool
    error_message: str


# In-memory cache for URL results: {url: LinkCheckResult}
URL_CACHE = {}

# Add regex patterns for links that should be ignored during scans.
IGNORE_PATTERNS = [
    re.compile(r"^https?://localhost(:\d+)?"),
    re.compile(r"^https?://127\.0\.0\.1(:\d+)?"),
    re.compile(r"^https?://\[::1\](:\d+)?"),
    # Add common placeholders and documentation stubs
    re.compile(r"\.run\.app"),
    re.compile(r"LOCATION|REGION|PROJECT|SERVICE_NAME|WELL_KNOWN_PATH"),
    re.compile(r"\.example\.com"),
    re.compile(r"your-agent-image-path|remote-host"),
    re.compile(r"\$\("),  # Ignore shell interpolation placeholders like $(gcloud ...)
]


@backoff.on_exception(
    backoff.expo,
    (requests.exceptions.ConnectionError, requests.exceptions.Timeout, RetriableError),
    max_tries=4,
    giveup=lambda e: (
        isinstance(e, requests.exceptions.HTTPError) and e.response.status_code < 500
    ),
)
def _check_url_with_retry(url: str) -> requests.Response:
    """Check a URL with retries on transient failures."""
    # Use a user agent to avoid being blocked by some sites
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    # Using GET as some servers behave unexpectedly with HEAD
    response = requests.get(url, headers=headers, timeout=10, allow_redirects=True)

    if response.status_code >= 500 or response.status_code == 429:
        raise RetriableError(f"Server error: {response.status_code}")

    return response


def check_link(url: str) -> LinkCheckResult:
    """Check if a link is broken, using cache if available.

    Returns:
        LinkCheckResult instance containing diagnostics.
    """
    print(f"Checking: {url}")
    if url in URL_CACHE:
        return URL_CACHE[url]

    # Ignore links matching specific regex patterns
    for pattern in IGNORE_PATTERNS:
        if pattern.search(url):
            result = LinkCheckResult(0, False, "Ignored pattern matching")
            URL_CACHE[url] = result
            return result

    try:
        response = _check_url_with_retry(url)
        if response.status_code >= 400:
            result = LinkCheckResult(
                response.status_code, True, f"HTTP {response.status_code}"
            )
        else:
            result = LinkCheckResult(response.status_code, False, "")
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else 0
        result = LinkCheckResult(status, True, f"HTTP Error: {e}")
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
        result = LinkCheckResult(0, True, f"Connection/Timeout Error: {e}")
    except Exception as e:
        result = LinkCheckResult(0, True, f"Error: {e}")

    URL_CACHE[url] = result
    return result


def extract_links(content: str) -> list[str]:
    """Extract absolute HTTP/HTTPS links from content."""
    # Find all strings starting with http:// or https:// and greedy match valid
    # URL characters. A negative lookbehind automatically excludes trailing
    # punctuation like periods or closing markdown brackets.
    regex = r'https?://[^\s\)\]\'"<>`{}]+(?<![.,;:!?\)\]\}`])'
    links = re.findall(regex, content)
    return list(set(links))  # Return unique links per file


def main():
    if len(sys.argv) < 2:
        print("Usage: python link_check.py <file1> <file2> ...")
        sys.exit(1)

    files = sys.argv[1:]
    total_files = len(files)
    broken_count = 0
    checked_urls = 0
    all_broken_links = []
    start_time = time.time()

    print(f"Starting link check on {total_files} files...")

    for i, file_path in enumerate(files, 1):
        try:
            with open(file_path, encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            continue

        links = extract_links(content)
        if not links:
            continue

        print(f"[{i}/{total_files}] Checking {file_path} ({len(links)} unique links)...")

        for link in links:
            checked_urls += 1
            result = check_link(link)
            if result.is_broken:
                broken_count += 1
                print(f"  [BROKEN] {link} -> {result.error_message}")
                all_broken_links.append((file_path, link, result.error_message))

    end_time = time.time()
    duration = end_time - start_time

    if all_broken_links:
        print("\n=== Broken Links Report ===")
        for fpath, lnk, emsg in all_broken_links:
            print(f"{fpath}\t{lnk}\t{emsg}")

    print("\n=== Summary ===")
    print(f"Total files checked: {total_files}")
    print(f"Total unique URLs checked: {checked_urls}")
    print(f"Total broken links found: {broken_count}")
    print(f"Cache size: {len(URL_CACHE)}")
    print(f"Time taken: {duration:.2f} seconds")

    if broken_count > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
