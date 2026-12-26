"""Speech-to-text through an OpenAI-compatible endpoint (Groq by default)."""
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

# Whisper tends to tidy speech up. A prompt in this style makes it more likely to keep fillers.
VERBATIM_HINT = "Umm, so, uh, I was, like, you know, working on it. Hmm, yeah, I mean..."


@dataclass
class Transcript:
    text: str
    words: list[dict]
    seconds: int = 0


class STTError(Exception):
    def __init__(self, code: str, retryable: bool = False):
        super().__init__(code)
        self.code, self.retryable = code, retryable


class WhisperAPI:
    name = "groq"

    def __init__(self, api_key: str, model: str, base_url: str, transport: httpx.BaseTransport | None = None):
        self.model = model
        self._client = httpx.Client(base_url=base_url, timeout=60, transport=transport,
                                    headers={"Authorization": f"Bearer {api_key}"})

    def transcribe(self, wav: bytes, language: str) -> Transcript:
        fields = {"model": self.model, "language": language, "response_format": "verbose_json",
                  "temperature": "0", "timestamp_granularities[]": ["word", "segment"]}
        if language == "en":
            fields["prompt"] = VERBATIM_HINT
        try:
            response = self._client.post("audio/transcriptions", data=fields,
                                         files={"file": ("answer.wav", wav, "audio/wav")})
            response.raise_for_status()
            body = response.json()
            words = [{"word": w["word"], "start_ms": int(w["start"] * 1000), "end_ms": int(w["end"] * 1000)}
                     for w in body.get("words") or []]
            return Transcript(body["text"].strip(), words, int(body.get("duration") or 0))
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            raise STTError(f"http_{status}", retryable=status == 429 or status >= 500) from exc
        except httpx.HTTPError as exc:
            raise STTError("network", retryable=True) from exc
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise STTError("bad_response") from exc


def get_stt() -> WhisperAPI | None:
    settings = get_settings()
    if settings.stt_provider != "groq" or not settings.groq_api_key:
        return None
    return WhisperAPI(settings.groq_api_key, settings.stt_model, settings.stt_base_url)
