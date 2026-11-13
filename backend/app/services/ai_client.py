from typing import Protocol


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


def get_ai_client() -> AIClient:
    return UnavailableAIClient()