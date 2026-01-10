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

    def get_model_info(self, model_name: str) -> dict:
        """Get detailed information about a model.
        
        Returns dict with keys:
        - name: Model name
        - is_vision: Whether model supports vision/multimodal
        - parameter_size: Estimated parameter count
        - recommendation: Human-readable recommendation
        - warning: Warning if model doesn't match use case
        """
        try:
            info = self._client.show(model_name)
            
            # Try to determine if vision-capable from model name and details
            is_vision = (
                "vision" in model_name.lower() or
                "llava" in model_name.lower() or
                "minicpm" in model_name.lower() or
                "moondream" in model_name.lower() or
                "gpt-4v" in model_name.lower()
            )
            
            # Extract parameter size from details if available
            details = info.get("details", {})
            param_size = details.get("parameter_size", "unknown")
            
            # Parse parameter count for recommendations
            warning = None
            recommendation = "OK"
            
            if isinstance(param_size, str):
                # Try to parse like "7B", "8B", "70B"
                if "B" in param_size:
                    try:
                        size = float(param_size.replace("B", "").strip())
                        if size > 40:
                            warning = f"Large model ({param_size}) - may be slow on limited VRAM"
                            recommendation = "Large"
                        elif size < 4:
                            warning = f"Small model ({param_size}) - lower quality output"
                            recommendation = "Small"
                        elif 7 <= size <= 13:
                            recommendation = "Optimal"
                        elif size > 13:
                            warning = f"Large model ({param_size}) - slower but higher quality"
                            recommendation = "Large"
                    except ValueError:
                        pass
            
            return {
                "name": model_name,
                "is_vision": is_vision,
                "parameter_size": param_size,
                "recommendation": recommendation,
                "warning": warning,
                "details": details,
            }
        except Exception as e:
            return {
                "name": model_name,
                "is_vision": False,
                "parameter_size": "unknown",
                "recommendation": "unknown",
                "warning": f"Could not fetch model info: {str(e)}",
                "details": {},
            }

    @staticmethod
    def get_system_vram() -> Optional[int]:
        """Detect available system VRAM in GB.
        
        Returns:
            VRAM in GB, or None if detection failed
        """
        try:
            import psutil
            # Get total memory in GB
            return int(psutil.virtual_memory().total / (1024**3))
        except ImportError:
            return None
        except Exception:
            return None

    @classmethod
    def recommend_models_for_vram(cls, vram_gb: int) -> dict:
        """Recommend models based on available VRAM.
        
        Args:
            vram_gb: Available VRAM in GB
            
        Returns:
            Dict with 'text' and 'vision' model recommendations
        """
        recommendations = {"text": [], "vision": [], "note": ""}
        
        if vram_gb < 4:
            recommendations["note"] = "⚠️ Very limited VRAM - consider GPU acceleration"
            recommendations["text"] = [
                {"name": "phi3:mini", "reason": "Tiny model, ~2GB"},
                {"name": "tinyllama:1b", "reason": "Ultra-lightweight, ~1GB"},
            ]
            recommendations["vision"] = [
                {"name": "moondream", "reason": "Lightest vision model, ~2GB"},
            ]
        elif vram_gb < 8:
            recommendations["note"] = "💡 For best experience, load one model at a time"
            recommendations["text"] = [
                {"name": "mistral:7b", "reason": "Fast, good quality, ~6GB"},
                {"name": "phi3:medium", "reason": "Balanced, ~4GB"},
            ]
            recommendations["vision"] = [
                {"name": "moondream", "reason": "Lightweight, ~2GB"},
            ]
        elif vram_gb < 16:
            recommendations["note"] = "✓ Good for running text + vision models"
            recommendations["text"] = [
                {"name": "llama3.1:8b", "reason": "Recommended, ~8GB (optimal)"},
                {"name": "mistral:7b", "reason": "Fast alternative, ~6GB"},
            ]
            recommendations["vision"] = [
                {"name": "minicpm-v", "reason": "High quality, ~4GB"},
                {"name": "moondream", "reason": "Lightweight option, ~2GB"},
            ]
        elif vram_gb < 32:
            recommendations["note"] = "✓ Excellent for running both models simultaneously"
            recommendations["text"] = [
                {"name": "llama3.1:8b", "reason": "Optimal balance, ~8GB"},
                {"name": "qwen2.5:14b", "reason": "Higher quality, ~14GB"},
            ]
            recommendations["vision"] = [
                {"name": "minicpm-v", "reason": "High quality, recommended, ~4GB"},
                {"name": "llava:13b", "reason": "Excellent vision, ~13GB"},
            ]
        else:
            recommendations["note"] = "🚀 Can run multiple models or larger models"
            recommendations["text"] = [
                {"name": "llama3.1:70b", "reason": "Excellent quality, ~65GB"},
                {"name": "qwen2.5:32b", "reason": "High performance, ~30GB"},
            ]
            recommendations["vision"] = [
                {"name": "llama3.2-vision:11b", "reason": "Advanced vision model, ~11GB"},
                {"name": "llava:13b", "reason": "Excellent quality, ~13GB"},
            ]
        
        return recommendations

    def transcribe_audio(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        model: str = "base"
    ) -> Optional[str]:
        """Transcribe audio file using OpenAI's Whisper model.
        
        Args:
            audio_path: Path to audio file
            language: Optional language code (e.g., 'en', 'es', 'fr')
            model: Whisper model size (tiny, base, small, medium, large)
                  Larger models are more accurate but slower
            
        Returns:
            Transcribed text, or None if transcription failed
        """
        try:
            import whisper
        except ImportError:
            print("Whisper not installed. Install with: pip install openai-whisper")
            return None
            
        if not audio_path.exists():
            return None
        
        try:
            # Load Whisper model (will auto-download on first use)
            # Using 'base' as default - good balance of speed/accuracy
            # Options: tiny, base, small, medium, large
            whisper_model = whisper.load_model(model)
            
            # Transcribe audio
            result = whisper_model.transcribe(
                str(audio_path),
                language=language,
                verbose=False
            )
            
            if result and 'text' in result:
                return result['text'].strip()
                
        except Exception as e:
            print(f"Whisper transcription error: {e}")
            
        return None
