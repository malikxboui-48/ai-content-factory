"""Stub video provider that creates placeholder files."""

from __future__ import annotations

from pathlib import Path

from .base import VideoProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class VideoStub(VideoProvider):
    def generate(self, image_path: str, video_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.mp4"
        path.write_text(f"[STUB VIDEO]\nprompt: {video_prompt[:100]}\n", encoding="utf-8")
        logger.info(f"[stub] Video placeholder: {path.name}")
        return str(path)
