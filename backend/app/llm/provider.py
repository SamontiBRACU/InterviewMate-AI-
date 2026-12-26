"""LLM access behind one small interface, so providers can be swapped by configuration."""
import json
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings


@dataclass
class LLMResult:
    data: dict
    input_tokens: int = 0
    output_tokens: int = 0


class LLMError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class LLMProvider(Protocol):
    name: str
    model: str

    def generate_json(self, system: str, prompt: str, schema: dict) -> LLMResult: ...


class GeminiProvider:
    name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, api_key: str, model: str, timeout: float, transport: httpx.BaseTransport | None = None):
        self.model = model
        self._client = httpx.Client(timeout=timeout, transport=transport, headers={"x-goog-api-key": api_key})

    def generate_json(self, system: str, prompt: str, schema: dict) -> LLMResult:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema},
        }
        try:
            response = self._client.post(f"{self.base_url}/{self.model}:generateContent", json=body)
            response.raise_for_status()
            payload = response.json()
            parts = payload["candidates"][0]["content"]["parts"]
            data = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"http_{exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise LLMError("network") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("bad_response") from exc
        usage = payload.get("usageMetadata", {})
        output = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
        return LLMResult(data, usage.get("promptTokenCount", 0), output)


def get_llm(timeout: float | None = None) -> LLMProvider | None:
    settings = get_settings()
    if settings.llm_provider != "gemini" or not settings.gemini_api_key:
        return None
    return GeminiProvider(settings.gemini_api_key, settings.gemini_model, timeout or settings.llm_timeout_seconds)
