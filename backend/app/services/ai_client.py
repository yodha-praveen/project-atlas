import json
import logging
import time
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
logger = logging.getLogger(__name__)


class AIUnavailableError(Exception):
    """No AI provider is configured."""


class AIProviderError(Exception):
    """The AI provider failed, timed out, or refused the request."""


class AIClient(Protocol):
    def generate(self, instructions: str, data: str) -> str:
        ...


class UnavailableAIClient:
    def generate(self, instructions: str, data: str) -> str:
        raise AIUnavailableError


def _default_transport(request: Request, timeout: float) -> bytes:
    with urlopen(request, timeout=timeout) as response:
        return response.read()


class GeminiAIClient:
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.8-flash",
        timeout_seconds: float = 30.0,
        transport: Callable[[Request, float], bytes] | None = None,
    ):
        self.api_key = api_key
        self.model = model.removeprefix("models/")
        self.timeout_seconds = timeout_seconds
        self.transport = transport or _default_transport

    def generate(self, instructions: str, data: str) -> str:
        url = f"{GEMINI_BASE_URL}/{self.model}:generateContent"
        body = json.dumps(
            {
                "systemInstruction": {"parts": [{"text": instructions}]},
                "contents": [{"role": "user", "parts": [{"text": data}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
        ).encode("utf-8")

        request = Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
        )

        raw_bytes: bytes | None = None
        for attempt in range(2):
            try:
                raw_bytes = self.transport(request, self.timeout_seconds)
                break
            except HTTPError as error:
                if error.code in (500, 502, 503, 504) and attempt == 0:
                    logger.warning("Gemini request returned HTTP %s; retrying once", error.code)
                    time.sleep(1.5)
                    continue
                logger.warning("Gemini request failed with HTTP %s", error.code)
                raise AIProviderError("AI provider request failed") from None
            except (URLError, TimeoutError, OSError) as error:
                logger.warning("Gemini request failed: %s", type(error).__name__)
                raise AIProviderError("AI provider request failed") from None

        try:
            payload = json.loads((raw_bytes or b"").decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            logger.warning("Gemini request failed: %s", type(error).__name__)
            raise AIProviderError("AI provider request failed") from None

        try:
            parts = payload["candidates"][0]["content"]["parts"]
            text = "".join(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict)
            ).strip()
        except (KeyError, IndexError, TypeError):
            logger.warning("Gemini response had unexpected structure")
            raise AIProviderError("AI provider returned an unexpected response") from None

        if not text:
            logger.warning("Gemini response was empty")
            raise AIProviderError("AI provider returned an empty response")

        return text


def get_ai_client() -> AIClient:
    if settings.ai_provider.strip().lower() == "gemini" and settings.ai_api_key.strip():
        return GeminiAIClient(
            api_key=settings.ai_api_key.strip(),
            model=settings.ai_model.strip() or "gemini-3.8-flash",
            timeout_seconds=settings.ai_timeout_seconds,
        )
    return UnavailableAIClient()
