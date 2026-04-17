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

"""Tests for the _multimodal helper module."""

import base64
import tempfile

from a2a.types import FilePart, FileWithBytes, TextPart

from google.agents.cli.run._multimodal import (
    build_a2a_parts,
    build_adk_sse_parts,
    build_agent_runtime_message,
)


def _create_temp_file(content: bytes, suffix: str) -> str:
    """Create a temp file with given content and return its path."""
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    f.write(content)
    f.close()
    return f.name


class TestBuildA2aParts:
    def test_text_only(self):
        parts = build_a2a_parts("hello", ())
        assert len(parts) == 1
        assert isinstance(parts[0].root, TextPart)
        assert parts[0].root.text == "hello"

    def test_text_with_file(self):
        file_path = _create_temp_file(b"fake image data", ".png")
        parts = build_a2a_parts("describe this", (file_path,))
        assert len(parts) == 2
        assert isinstance(parts[0].root, TextPart)
        assert parts[0].root.text == "describe this"
        assert isinstance(parts[1].root, FilePart)
        file_data = parts[1].root.file
        assert isinstance(file_data, FileWithBytes)
        assert file_data.mime_type == "image/png"
        assert base64.b64decode(file_data.bytes) == b"fake image data"

    def test_multiple_files(self):
        f1 = _create_temp_file(b"img1", ".jpg")
        f2 = _create_temp_file(b"doc1", ".pdf")
        parts = build_a2a_parts("check these", (f1, f2))
        assert len(parts) == 3
        # First is text
        assert isinstance(parts[0].root, TextPart)
        # Second is jpg
        assert isinstance(parts[1].root, FilePart)
        assert parts[1].root.file.mime_type == "image/jpeg"
        # Third is pdf
        assert isinstance(parts[2].root, FilePart)
        assert parts[2].root.file.mime_type == "application/pdf"

    def test_unknown_mime_type(self):
        file_path = _create_temp_file(b"binary data", ".xyz123")
        parts = build_a2a_parts("test", (file_path,))
        assert len(parts) == 2
        assert isinstance(parts[1].root, FilePart)
        assert parts[1].root.file.mime_type == "application/octet-stream"

    def test_empty_message_with_file(self):
        file_path = _create_temp_file(b"data", ".png")
        parts = build_a2a_parts("", (file_path,))
        # Empty message should not produce a TextPart
        assert len(parts) == 1
        assert isinstance(parts[0].root, FilePart)


class TestBuildAgentEngineMessage:
    def test_text_only_returns_string(self):
        result = build_agent_runtime_message("hello", ())
        assert result == "hello"

    def test_with_file_returns_content_dict(self):
        file_path = _create_temp_file(b"fake image data", ".png")
        result = build_agent_runtime_message("describe this", (file_path,))
        assert isinstance(result, dict)
        parts = result["parts"]
        assert len(parts) == 2
        assert parts[0] == {"text": "describe this"}
        assert "inline_data" in parts[1]
        assert parts[1]["inline_data"]["mime_type"] == "image/png"
        assert base64.b64decode(parts[1]["inline_data"]["data"]) == b"fake image data"

    def test_gs_uri_uses_file_data(self):
        result = build_agent_runtime_message("check", ("gs://bucket/file.png",))
        assert isinstance(result, dict)
        parts = result["parts"]
        assert len(parts) == 2
        assert "file_data" in parts[1]
        assert parts[1]["file_data"]["file_uri"] == "gs://bucket/file.png"
        assert parts[1]["file_data"]["mime_type"] == "image/png"


class TestBuildAdkSseParts:
    def test_text_only(self):
        parts = build_adk_sse_parts("hello", ())
        assert parts == [{"text": "hello"}]

    def test_text_with_file(self):
        file_path = _create_temp_file(b"fake image data", ".png")
        parts = build_adk_sse_parts("describe this", (file_path,))
        assert len(parts) == 2
        assert parts[0] == {"text": "describe this"}
        assert "inline_data" in parts[1]
        inline = parts[1]["inline_data"]
        assert inline["mime_type"] == "image/png"
        assert base64.b64decode(inline["data"]) == b"fake image data"

    def test_multiple_files(self):
        f1 = _create_temp_file(b"img1", ".jpg")
        f2 = _create_temp_file(b"audio1", ".mp3")
        parts = build_adk_sse_parts("check", (f1, f2))
        assert len(parts) == 3
        assert parts[0] == {"text": "check"}
        assert parts[1]["inline_data"]["mime_type"] == "image/jpeg"
        assert parts[2]["inline_data"]["mime_type"] == "audio/mpeg"

    def test_empty_message_with_file(self):
        file_path = _create_temp_file(b"data", ".png")
        parts = build_adk_sse_parts("", (file_path,))
        assert len(parts) == 1
        assert "inline_data" in parts[0]
