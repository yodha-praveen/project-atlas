import json
import logging
import time
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
logger = logging.getLogger(__name__)


AI_BUSY_MSG = (
    "Our AI engine is currently experiencing high demand. "
    "Please wait 15–30 seconds and try again."
)
AI_RATE_LIMIT_MSG = (
    "AI request capacity is temporarily full. "
    "Please wait a minute before retrying."
)
AI_TIMEOUT_MSG = (
    "Generating your tailored response took longer than expected. "
    "Please click retry to run it again."
)
AI_NETWORK_MSG = (
    "Unable to reach the AI service due to a temporary connection issue. "
    "Please try again shortly."
)
AI_INCOMPLETE_MSG = (
    "The AI returned an incomplete structure for this role. "
    "Please retry—it usually resolves on the next attempt."
)
AI_CREDENTIALS_MSG = (
    "AI generation is temporarily unavailable while service configuration is being updated."
)


class AIUnavailableError(Exception):
    """No AI provider is configured."""


class AIProviderError(Exception):
    """The AI provider failed, timed out, or refused the request."""

    def __init__(self, user_message: str = AI_BUSY_MSG):
        super().__init__(user_message)
        self.user_message = user_message


def format_ai_error_detail(exc: Exception) -> str:
    if isinstance(exc, AIProviderError):
        return exc.user_message or AI_BUSY_MSG
    return AI_INCOMPLETE_MSG


def _http_error_message(code: int) -> str:
    if code == 429:
        return AI_RATE_LIMIT_MSG
    if code in (401, 403):
        return AI_CREDENTIALS_MSG
    if code in (500, 502, 503, 504):
        return AI_BUSY_MSG
    return AI_NETWORK_MSG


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
                raise AIProviderError(_http_error_message(error.code)) from None
            except TimeoutError:
                logger.warning("Gemini request failed: TimeoutError")
                raise AIProviderError(AI_TIMEOUT_MSG) from None
            except URLError as error:
                logger.warning("Gemini request failed: URLError (%s)", error.reason)
                if isinstance(error.reason, TimeoutError):
                    raise AIProviderError(AI_TIMEOUT_MSG) from None
                raise AIProviderError(AI_NETWORK_MSG) from None
            except OSError as error:
                logger.warning("Gemini request failed: %s", type(error).__name__)
                raise AIProviderError(AI_NETWORK_MSG) from None

        try:
            payload = json.loads((raw_bytes or b"").decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            logger.warning("Gemini request failed: %s", type(error).__name__)
            raise AIProviderError(AI_INCOMPLETE_MSG) from None

        try:
            parts = payload["candidates"][0]["content"]["parts"]
            text = "".join(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict)
            ).strip()
        except (KeyError, IndexError, TypeError):
            logger.warning("Gemini response had unexpected structure")
            raise AIProviderError(AI_INCOMPLETE_MSG) from None

        if not text:
            logger.warning("Gemini response was empty")
            raise AIProviderError(AI_INCOMPLETE_MSG)

        return text


def get_ai_client() -> AIClient:
    if settings.ai_provider.strip().lower() == "gemini" and settings.ai_api_key.strip():
        return GeminiAIClient(
            api_key=settings.ai_api_key.strip(),
            model=settings.ai_model.strip() or "gemini-3.8-flash",
            timeout_seconds=settings.ai_timeout_seconds,
        )
    return UnavailableAIClient()
