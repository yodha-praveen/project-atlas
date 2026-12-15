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


def test_gemini_client_sets_specific_user_messages(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError
    from app.services.ai_client import (
        AI_BUSY_MSG,
        AI_INCOMPLETE_MSG,
        AI_RATE_LIMIT_MSG,
        AI_TIMEOUT_MSG,
        format_ai_error_detail,
    )
    from app.services.analysis_prompt import InvalidAnalysisError

    monkeypatch.setattr("app.services.ai_client.time.sleep", lambda _s: None)

    for code, expected in [
        (503, AI_BUSY_MSG),
        (429, AI_RATE_LIMIT_MSG),
    ]:
        def http_fail(_req, _timeout, err_code=code):
            raise HTTPError("https://example.com", err_code, "err", {}, BytesIO())

        client = GeminiAIClient(api_key="secret-key", transport=http_fail)
        with pytest.raises(AIProviderError) as exc_info:
            client.generate("inst", "data")
        assert format_ai_error_detail(exc_info.value) == expected

    timeout_client = GeminiAIClient(
        api_key="secret-key",
        transport=lambda _r, _t: (_ for _ in ()).throw(TimeoutError()),
    )
    with pytest.raises(AIProviderError) as exc_info:
        timeout_client.generate("inst", "data")
    assert format_ai_error_detail(exc_info.value) == AI_TIMEOUT_MSG

    assert format_ai_error_detail(InvalidAnalysisError("bad json")) == AI_INCOMPLETE_MSG
