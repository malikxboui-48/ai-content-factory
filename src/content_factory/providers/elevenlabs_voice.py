"""ElevenLabs voice provider with stub fallback."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import VoiceProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


DEFAULT_VOICE_IDS = {
    "narrator": "TX3LPaxmHKxFdv7VOQHJ",   # Liam — young American male
    "hero":     "TX3LPaxmHKxFdv7VOQHJ",   # Liam
    "villain":  "TX3LPaxmHKxFdv7VOQHJ",   # Liam
    "default":  "TX3LPaxmHKxFdv7VOQHJ",   # Liam
}


def _resolve_voice_id(voice_assignment: str) -> str:
    env_key = f"ELEVENLABS_VOICE_{voice_assignment.upper()}"
    override = os.environ.get(env_key, "").strip()
    if override:
        return override
    return DEFAULT_VOICE_IDS.get(voice_assignment, DEFAULT_VOICE_IDS["default"])


class ElevenLabsVoice(VoiceProvider):
    def __init__(self):
        self.api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
        self.base_url = os.environ.get("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io/v1").rstrip("/")
        self.model_id = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_turbo_v2_5").strip()
        self.output_format = os.environ.get("ELEVENLABS_OUTPUT_FORMAT", "mp3_44100_128").strip()
        if not self.api_key:
            raise EnvironmentError("ELEVENLABS_API_KEY is not set")

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _post(self, voice_id: str, payload: dict) -> bytes:
        headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        params = {"output_format": self.output_format}
        with httpx.Client(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
            response = client.post(
                f"{self.base_url}/text-to-speech/{voice_id}",
                headers=headers,
                params=params,
                json=payload,
            )
            if response.status_code >= 400:
                detail = ""
                try:
                    detail = response.json()
                except Exception:
                    detail = response.text[:300]
                raise httpx.HTTPStatusError(
                    f"ElevenLabs {response.status_code}: {detail}",
                    request=response.request,
                    response=response,
                )
            return response.content

    def synthesize(self, text: str, voice_assignment: str, line_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        voice_id = _resolve_voice_id(voice_assignment)
        path = output_dir / f"{line_id}.mp3"

        payload = {
            "text": text,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": 0.35,
                "similarity_boost": 0.75,
                "style": 0.45,
                "use_speaker_boost": True,
            },
        }

        try:
            audio = self._post(voice_id, payload)
        except httpx.HTTPStatusError as e:
            logger.error(
                f"ElevenLabs TTS failed for line_id={line_id} voice={voice_assignment} "
                f"voice_id={voice_id} model={self.model_id}: {e}"
            )
            raise

        path.write_bytes(audio)
        logger.info(f"Voice line synthesized: {path.name} ({len(audio)} bytes, voice={voice_assignment})")
        return str(path)


class VoiceStub(VoiceProvider):
    def synthesize(self, text: str, voice_assignment: str, line_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{line_id}.mp3"
        path.write_text(f"[STUB AUDIO]\ntext: {text}\nvoice: {voice_assignment}\n", encoding="utf-8")
        logger.info(f"[stub] Audio placeholder: {path.name}")
        return str(path)

