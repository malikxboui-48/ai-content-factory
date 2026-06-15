"""ElevenLabs voice provider with stub fallback."""

from __future__ import annotations

import os
from pathlib import Path

from .base import VoiceProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)

VOICE_IDS = {
    "narrator": "pNInz6obpgDQGcFmaJgB",
    "hero": "EXAVITQu4vr4xnSDxMaL",
    "villain": "VR6AewLTigWG4xSOukaG",
    "default": "pNInz6obpgDQGcFmaJgB",
}


class ElevenLabsVoice(VoiceProvider):
    def __init__(self):
        self.api_key = os.environ.get("ELEVENLABS_API_KEY", "")
        self.base_url = "https://api.elevenlabs.io/v1"
        if not self.api_key:
            raise EnvironmentError("ELEVENLABS_API_KEY is not set")

    def synthesize(self, text: str, voice_assignment: str, line_id: str, output_dir: Path) -> str:
        import httpx

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        voice_id = VOICE_IDS.get(voice_assignment, VOICE_IDS["default"])
        path = output_dir / f"{line_id}.mp3"

        headers = {"xi-api-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "text": text,
            "model_id": "eleven_monolingual_v1",
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
        }
        with httpx.Client(timeout=60) as client:
            response = client.post(
                f"{self.base_url}/text-to-speech/{voice_id}",
                headers=headers,
                json=payload,
            )
        response.raise_for_status()
        path.write_bytes(response.content)
        logger.info(f"Voice line synthesized: {path.name}")
        return str(path)


class VoiceStub(VoiceProvider):
    def synthesize(self, text: str, voice_assignment: str, line_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{line_id}.mp3"
        path.write_text(f"[STUB AUDIO]\ntext: {text}\nvoice: {voice_assignment}\n", encoding="utf-8")
        logger.info(f"[stub] Audio placeholder: {path.name}")
        return str(path)
