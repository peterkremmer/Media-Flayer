"""Ollama LLM client implementation."""

import base64
from pathlib import Path
from typing import Optional

try:
    import ollama
    from ollama import ResponseError

    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    ollama = None
    ResponseError = Exception

from .base import LLMClient, LLMResponse


class OllamaClient(LLMClient):
    """Ollama API client for local LLM inference."""

    # Recommended models
    DEFAULT_TEXT_MODEL = "llama3.1:8b"
    DEFAULT_VISION_MODEL = "minicpm-v"

    # Alternative models
    TEXT_MODELS = [
        "llama3.1:8b",
        "llama3.1:70b",
        "mistral:7b",
        "qwen2.5:7b",
        "phi3:medium",
    ]

    VISION_MODELS = [
        "minicpm-v",
        "llava:7b",
        "llava:13b",
        "llama3.2-vision:11b",
        "moondream",
    ]

    def __init__(
        self,
        model: str = DEFAULT_TEXT_MODEL,
        vision_model: str = DEFAULT_VISION_MODEL,
        base_url: Optional[str] = None,
        context_length: int = 32768,
        max_tokens: int = 4096,
    ):
        super().__init__(model, base_url)
        self.vision_model = vision_model
        self.context_length = context_length
        self.max_tokens = max_tokens

        if not OLLAMA_AVAILABLE:
            raise ImportError(
                "ollama package not installed. Install with: pip install ollama"
            )

        # Configure client with custom base URL if provided
        if base_url:
            self._client = ollama.Client(host=base_url)
        else:
            self._client = ollama.Client()

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        format_json: bool = False,
    ) -> LLMResponse:
        """Send a chat message and get a response."""
        try:
            messages = []

            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            messages.append({"role": "user", "content": prompt})

            kwargs = {
                "model": self.model,
                "messages": messages,
                "options": {
                    "num_ctx": self.context_length,
                    "num_predict": self.max_tokens,
                }
            }

            if format_json:
                kwargs["format"] = "json"

            response = self._client.chat(**kwargs)

            return LLMResponse(
                content=response["message"]["content"],
                model=self.model,
                raw_response=response,
            )

        except ResponseError as e:
            return LLMResponse(
                content="",
                model=self.model,
                error=f"Ollama error: {str(e)}",
            )
        except Exception as e:
            return LLMResponse(
                content="",
                model=self.model,
                error=f"Error: {str(e)}",
            )

    def chat_with_image(
        self,
        prompt: str,
        image_path: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """Send a chat message with an image using vision model."""
        try:
            # Read and encode image
            image_path = Path(image_path)
            if not image_path.exists():
                return LLMResponse(
                    content="",
                    model=self.vision_model,
                    error=f"Image not found: {image_path}",
                )

            # Read image as base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            messages = []

            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            messages.append(
                {
                    "role": "user",
                    "content": prompt,
                    "images": [image_data],
                }
            )

            response = self._client.chat(
                model=self.vision_model,
                messages=messages,
                options={
                    "num_ctx": self.context_length,
                    "num_predict": self.max_tokens,
                }
            )

            return LLMResponse(
                content=response["message"]["content"],
                model=self.vision_model,
                raw_response=response,
            )

        except ResponseError as e:
            return LLMResponse(
                content="",
                model=self.vision_model,
                error=f"Ollama error: {str(e)}",
            )
        except Exception as e:
            return LLMResponse(
                content="",
                model=self.vision_model,
                error=f"Error: {str(e)}",
            )

    def is_available(self) -> bool:
        """Check if Ollama service is available."""
        try:
            self._client.list()
            return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """List available Ollama models."""
        try:
            response = self._client.list()
            # Handle both old and new ollama API response formats
            # New format: response is a ListResponse object with 'models' attribute
            # Old format: response is a dict with 'models' key
            if hasattr(response, 'models'):
                # New ollama package format (0.2+)
                models = response.models
                return [model.model if hasattr(model, 'model') else str(model) for model in models]
            elif isinstance(response, dict):
                # Old format
                return [model["name"] for model in response.get("models", [])]
            else:
                return []
        except Exception as e:
            print(f"Error listing models: {e}")
            return []

    def has_model(self, model_name: str) -> bool:
        """Check if a specific model is available."""
        models = self.list_models()
        # Check for exact match or partial match (e.g., "llama3.1" matches "llama3.1:8b")
        for m in models:
            if model_name in m or m in model_name:
                return True
        return False

    def pull_model(self, model_name: str) -> bool:
        """Pull/download a model."""
        try:
            self._client.pull(model_name)
            return True
        except Exception:
            return False

    @classmethod
    def get_provider_name(cls) -> str:
        return "Ollama"

    @classmethod
    def get_recommended_text_models(cls) -> list[dict]:
        """Get list of recommended text models with descriptions."""
        return [
            {
                "name": "llama3.1:8b",
                "description": "Good balance of speed and quality (recommended)",
                "vram": "~8GB",
            },
            {
                "name": "mistral:7b",
                "description": "Fast, good for general tasks",
                "vram": "~6GB",
            },
            {
                "name": "qwen2.5:7b",
                "description": "Good for technical content",
                "vram": "~6GB",
            },
        ]

    @classmethod
    def get_recommended_vision_models(cls) -> list[dict]:
        """Get list of recommended vision models with descriptions."""
        return [
            {
                "name": "minicpm-v",
                "description": "GPT-4V level quality, efficient (recommended)",
                "vram": "~4GB",
            },
            {
                "name": "llava:7b",
                "description": "Good general purpose vision",
                "vram": "~8GB",
            },
            {
                "name": "moondream",
                "description": "Lightweight, fast",
                "vram": "~2GB",
            },
        ]
