"""Abstract Base AI Provider for REVORA Review Engine."""

from abc import ABC, abstractmethod
from typing import Optional


class BaseAIProvider(ABC):
    def __init__(self, model_name: str, api_key: Optional[str] = None):
        self.model_name = model_name
        self.api_key = api_key

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g. 'gemini', 'openai', 'ollama', 'mock')."""
        pass

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        """Generate text completion from prompt."""
        pass

    @abstractmethod
    async def check_health(self) -> bool:
        """Check provider connectivity and credentials."""
        pass
