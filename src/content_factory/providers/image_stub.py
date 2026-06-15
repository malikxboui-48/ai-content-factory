"""Stub image provider that creates placeholder files."""

from __future__ import annotations

from pathlib import Path

from .base import ImageProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class ImageStub(ImageProvider):
    def generate(self, prompt: str, negative_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.png"
        path.write_text(f"[STUB IMAGE]\nprompt: {prompt[:100]}\n", encoding="utf-8")
        logger.info(f"[stub] Image placeholder: {path.name}")
        return str(path)
