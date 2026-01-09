"""AnythingLLM API client implementation."""

import base64
from pathlib import Path
from typing import Optional
import requests

from llm.base import LLMClient, LLMResponse


class AnythingLLMClient(LLMClient):
    """AnythingLLM API client for local LLM inference."""

    DEFAULT_BASE_URL = "http://localhost:3001/api"

    def __init__(
        self,
        api_key: str,
        workspace: str = "youtube-summarizer",
        base_url: Optional[str] = None,
        model: str = "default",
    ):
        """
        Initialize AnythingLLM client.

        Args:
            api_key: AnythingLLM API key
            workspace: Workspace slug to use
            base_url: API base URL (default: http://localhost:3001/api)
            model: Model name (AnythingLLM uses configured model)
        """
        super().__init__(model, base_url or self.DEFAULT_BASE_URL)
        self.api_key = api_key
        self.workspace = workspace
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        })

    def _make_request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[dict] = None,
    ) -> requests.Response:
        """Make an API request."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        return self._session.request(method, url, json=json_data, timeout=120)

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        format_json: bool = False,
    ) -> LLMResponse:
        """Send a chat message and get a response."""
        try:
            # Combine system prompt with user prompt if provided
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"

            # Add JSON instruction if needed
            if format_json:
                full_prompt += "\n\nRespond with valid JSON only."

            # Send to workspace chat
            response = self._make_request(
                "POST",
                f"v1/workspace/{self.workspace}/chat",
                json_data={
                    "message": full_prompt,
                    "mode": "chat",
                },
            )

            if response.status_code == 200:
                data = response.json()
                text_response = data.get("textResponse", "")

                return LLMResponse(
                    content=text_response,
                    model=self.model,
                    raw_response=data,
                )
            else:
                return LLMResponse(
                    content="",
                    model=self.model,
                    error=f"API error: {response.status_code} - {response.text}",
                )

        except requests.Timeout:
            return LLMResponse(
                content="",
                model=self.model,
                error="Request timed out",
            )
        except requests.RequestException as e:
            return LLMResponse(
                content="",
                model=self.model,
                error=f"Request error: {str(e)}",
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
        """
        Send a chat message with an image.

        Note: AnythingLLM's vision support depends on the underlying model.
        This implementation uploads the image as an attachment.
        """
        try:
            image_path = Path(image_path)
            if not image_path.exists():
                return LLMResponse(
                    content="",
                    model=self.model,
                    error=f"Image not found: {image_path}",
                )

            # Read and encode image
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # Determine mime type
            suffix = image_path.suffix.lower()
            mime_types = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
            }
            mime_type = mime_types.get(suffix, "image/jpeg")

            # Combine prompts
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"

            # Send with attachment
            # Note: This may need adjustment based on AnythingLLM's actual API
            response = self._make_request(
                "POST",
                f"v1/workspace/{self.workspace}/chat",
                json_data={
                    "message": full_prompt,
                    "mode": "chat",
                    "attachments": [
                        {
                            "type": mime_type,
                            "data": f"data:{mime_type};base64,{image_data}",
                            "name": image_path.name,
                        }
                    ],
                },
            )

            if response.status_code == 200:
                data = response.json()
                text_response = data.get("textResponse", "")

                return LLMResponse(
                    content=text_response,
                    model=self.model,
                    raw_response=data,
                )
            else:
                return LLMResponse(
                    content="",
                    model=self.model,
                    error=f"API error: {response.status_code} - {response.text}",
                )

        except Exception as e:
            return LLMResponse(
                content="",
                model=self.model,
                error=f"Error: {str(e)}",
            )

    def is_available(self) -> bool:
        """Check if AnythingLLM service is available."""
        try:
            response = self._make_request("GET", "v1/auth")
            return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """List available models (returns workspace info)."""
        try:
            response = self._make_request("GET", "v1/workspaces")
            if response.status_code == 200:
                data = response.json()
                workspaces = data.get("workspaces", [])
                return [w.get("slug", w.get("name", "unknown")) for w in workspaces]
            return []
        except Exception:
            return []

    def list_workspaces(self) -> list[dict]:
        """List available workspaces."""
        try:
            response = self._make_request("GET", "v1/workspaces")
            if response.status_code == 200:
                data = response.json()
                return data.get("workspaces", [])
            return []
        except Exception:
            return []

    def create_workspace(self, name: str) -> Optional[dict]:
        """Create a new workspace."""
        try:
            response = self._make_request(
                "POST",
                "v1/workspace/new",
                json_data={"name": name},
            )
            if response.status_code == 200:
                return response.json().get("workspace")
            return None
        except Exception:
            return None

    def ensure_workspace(self) -> bool:
        """Ensure the workspace exists, create if not."""
        try:
            workspaces = self.list_workspaces()
            workspace_slugs = [w.get("slug") for w in workspaces]

            if self.workspace not in workspace_slugs:
                result = self.create_workspace(self.workspace)
                return result is not None

            return True
        except Exception:
            return False

    @classmethod
    def get_provider_name(cls) -> str:
        return "AnythingLLM"
