from io import BytesIO
import json
from urllib.error import HTTPError, URLError

import pytest

from app.core.config import settings
from app.services.ai_client import (
    AIProviderError,
    GeminiAIClient,
    UnavailableAIClient,
    get_ai_client,
)


def test_get_ai_client_returns_unavailable_without_key(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "ai_api_key", "")

    assert isinstance(get_ai_client(), UnavailableAIClient)


def test_get_ai_client_returns_gemini_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "ai_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_model", "gemini-3.8-flash")

    client = get_ai_client()
    assert isinstance(client, GeminiAIClient)
    assert client.model == "gemini-3.8-flash"


def test_gemini_client_builds_request_and_extracts_text():
    captured = {}

    def fake_transport(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return json.dumps(
            {
                "candidates": [
                    {"content": {"parts": [{"text": '{"summary": "Great fit"}'}]}}
                ]
            }
        ).encode("utf-8")

    client = GeminiAIClient(
        api_key="secret-key",
        model="models/gemini-3.8-flash",
        timeout_seconds=12.0,
        transport=fake_transport,
    )

    result = client.generate("System rules", "<candidate>Python</candidate>")

    assert result == '{"summary": "Great fit"}'
    assert "secret-key" not in captured["url"]
    assert captured["url"].endswith("/models/gemini-3.8-flash:generateContent")
    assert captured["headers"]["X-goog-api-key"] == "secret-key"
    assert captured["body"]["systemInstruction"]["parts"][0]["text"] == "System rules"
    assert captured["body"]["contents"][0]["parts"][0]["text"] == "<candidate>Python</candidate>"
    assert captured["timeout"] == 12.0


@pytest.mark.parametrize(
    "error",
    [
        HTTPError("https://example.com", 429, "Rate limit", {}, BytesIO(b"")),
        URLError("DNS failure"),
        TimeoutError("timed out"),
    ],
)
def test_gemini_client_maps_transport_errors_to_provider_error(error):
    def failing_transport(request, timeout):
        raise error

    client = GeminiAIClient(api_key="secret-key", transport=failing_transport)

    with pytest.raises(AIProviderError):
        client.generate("inst", "data")


@pytest.mark.parametrize(
    "raw_response",
    [
        b"not-json",
        b"{}",
        json.dumps({"candidates": [{"content": {"parts": [{"text": "   "}]}}]}).encode("utf-8"),
    ],
)
def test_gemini_client_rejects_malformed_or_empty_responses(raw_response):
    client = GeminiAIClient(
        api_key="secret-key",
        transport=lambda req, timeout: raw_response,
    )

    with pytest.raises(AIProviderError):
        client.generate("inst", "data")
