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

"""Tests for GCP utility functions."""

import sys
from unittest.mock import MagicMock, patch

import pytest
import requests

import google.agents.cli.auth
from google.agents.cli.scaffold.utils.gcp import (
    enable_vertex_ai_api,
    get_project_number,
    get_user_agent,
    get_x_goog_api_client_header,
    verify_credentials_and_vertex,
)


@pytest.fixture(autouse=True)
def reset_adc_cache():
    """Reset the module-level ADC cache around every test so mocks don't leak."""
    google.agents.cli.auth._adc_credentials = None
    yield
    google.agents.cli.auth._adc_credentials = None


@pytest.fixture
def mock_gcp_auth():
    """Fixture to mock Google Auth and Request"""
    with (
        patch("google.auth.default") as mock_auth,
        patch("google.auth.transport.requests.Request") as mock_request,
    ):
        mock_creds = MagicMock()
        mock_creds.token = "fake-token"
        mock_auth.return_value = (mock_creds, "fake-project")

        yield mock_auth, mock_request, mock_creds


@patch("google.agents.cli.scaffold.utils.gcp.get_current_version", return_value="1.0.0")
def test_get_user_agent(mock_get_version):
    """Test get_user_agent returns expected format"""
    ua = get_user_agent()
    assert "1.0.0" in ua
    assert "agents-cli" in ua


@patch("google.agents.cli.scaffold.utils.gcp.get_current_version", return_value="1.0.0")
def test_get_user_agent_with_context(mock_get_version):
    """Test get_user_agent with context returns expected format"""
    ua = get_user_agent(context="agent-garden")
    assert "ag1.0.0" in ua


@patch("google.agents.cli.scaffold.utils.gcp.get_current_version", return_value="1.0.0")
def test_get_x_goog_api_client_header(mock_get_version):
    """Test get_x_goog_api_client_header returns expected format"""
    header = get_x_goog_api_client_header()
    assert "1.0.0" in header
    assert "agents-cli" in header
    assert "gl-python/" in header
    python_version = (
        f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    )
    assert f"gl-python/{python_version}" in header


@patch("requests.get")
@patch("google.agents.cli.scaffold.utils.gcp.get_current_version")
def test_get_project_number_success(mock_get_version, mock_get, mock_gcp_auth):
    """Test get_project_number returns project number on success"""
    mock_get_version.return_value = "1.0.0"

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 200
    mock_response.json.return_value = {"projectNumber": "12345"}
    mock_get.return_value = mock_response

    project_number = get_project_number("fake-project")

    assert project_number == "12345"

    call_args = mock_get.call_args
    _, kwargs = call_args
    headers = kwargs["headers"]

    assert headers["Authorization"] == "Bearer fake-token"
    assert "1.0.0" in headers["User-Agent"]
    assert "agents-cli" in headers["User-Agent"]
    assert "gl-python" in headers["x-goog-api-client"]


@patch("requests.get")
def test_get_project_number_permission_denied(mock_get, mock_gcp_auth):
    """Test get_project_number raises PermissionError on 403"""

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 403
    mock_get.return_value = mock_response

    with pytest.raises(PermissionError):
        get_project_number("fake-project")


@patch("requests.get")
def test_get_project_number_not_found(mock_get, mock_gcp_auth):
    """Test get_project_number raises ValueError on 404"""

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 404
    mock_get.return_value = mock_response

    with pytest.raises(ValueError):
        get_project_number("fake-project")


@patch("requests.post")
def test_verify_credentials_and_vertex_success(mock_post, mock_gcp_auth):
    """Test verify_credentials_and_vertex returns project info on success"""

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 200
    mock_post.return_value = mock_response

    result = verify_credentials_and_vertex(interactive=False)

    assert result["project"] == "fake-project"
    assert result["account"] == "N/A"

    # Verify requests.post was called with correct arguments
    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert "aiplatform.googleapis.com" in args[0]
    assert "fake-project" in args[0]
    assert kwargs["headers"]["Authorization"] == "Bearer fake-token"
    assert kwargs["json"] == {"contents": [{"role": "user", "parts": [{"text": "Hi"}]}]}


@patch("requests.post")
def test_verify_credentials_and_vertex_api_not_enabled_non_interactive(
    mock_post, mock_gcp_auth
):
    """Test verify_credentials_and_vertex raises Exception when API not enabled and interactive=False"""

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 403
    mock_response.json.return_value = {
        "error": {"message": "aiplatform.googleapis.com is not enabled"}
    }
    mock_post.return_value = mock_response

    with pytest.raises(Exception) as excinfo:
        verify_credentials_and_vertex(interactive=False)
    assert "Vertex AI API is not enabled" in str(excinfo.value)


@patch("requests.post")
@patch("rich.prompt.Confirm.ask")
def test_verify_credentials_and_vertex_api_not_enabled_interactive_decline(
    mock_confirm, mock_post, mock_gcp_auth
):
    """Test verify_credentials_and_vertex raises Exception when user declines to enable API"""

    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 403
    mock_response.json.return_value = {
        "error": {"message": "aiplatform.googleapis.com is not enabled"}
    }
    mock_post.return_value = mock_response
    mock_confirm.return_value = False

    with pytest.raises(Exception) as excinfo:
        verify_credentials_and_vertex(interactive=True)
    assert "user declined to enable it" in str(excinfo.value)


@patch("google.agents.cli.scaffold.utils.gcp.run_gcloud_command")
@patch("requests.post")
@patch("time.sleep")
def test_enable_vertex_ai_api_success(mock_sleep, mock_post, mock_gcloud, mock_gcp_auth):
    """Test enable_vertex_ai_api polls until success"""
    mock_gcloud.return_value = MagicMock(returncode=0)

    mock_resp1 = MagicMock(spec=requests.Response)
    mock_resp1.status_code = 403
    mock_resp1.json.return_value = {
        "error": {"message": "aiplatform.googleapis.com is not enabled"}
    }

    mock_resp2 = MagicMock(spec=requests.Response)
    mock_resp2.status_code = 200

    mock_post.side_effect = [mock_resp1, mock_resp2]

    result = enable_vertex_ai_api("fake-project")

    assert result is True
    assert mock_post.call_count == 2
