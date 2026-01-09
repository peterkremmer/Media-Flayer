"""Abstract base class for LLM clients."""

from abc import ABC, abstractmethod
from typing import Optional, Any
from dataclasses import dataclass


@dataclass
class LLMResponse:
    """Response from an LLM."""

    content: str
    model: str
    raw_response: Optional[Any] = None
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        return self.error is None


class LLMClient(ABC):
    """Abstract base class for LLM integrations."""

    def __init__(self, model: str, base_url: Optional[str] = None):
        self.model = model
        self.base_url = base_url

    @abstractmethod
    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        format_json: bool = False,
    ) -> LLMResponse:
        """Send a chat message and get a response."""
        pass

    @abstractmethod
    def chat_with_image(
        self,
        prompt: str,
        image_path: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """Send a chat message with an image (vision model)."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the LLM service is available."""
        pass

    @abstractmethod
    def list_models(self) -> list[str]:
        """List available models."""
        pass

    @classmethod
    @abstractmethod
    def get_provider_name(cls) -> str:
        """Get the name of this LLM provider."""
        pass
