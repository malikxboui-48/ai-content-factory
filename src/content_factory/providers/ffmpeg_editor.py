"""FFmpeg editor provider for final video assembly."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .base import EditorProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class FFmpegEditor(EditorProvider):
    def __init__(self):
        self.ffmpeg_path = os.environ.get("FFMPEG_PATH", "ffmpeg")

    def _is_available(self) -> bool:
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-version"],
                capture_output=True,
                timeout=10,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def assemble(self, project_path: Path, manifest) -> str:
        if not self._is_available():
            logger.warning("FFmpeg not available — skipping render")
            return ""

        clips_dir = project_path / "clips"
        final_dir = project_path / "final"
        final_dir.mkdir(parents=True, exist_ok=True)
        output_path = final_dir / "final.mp4"

        # Only use real MP4 files (not stub text files)
        clip_files = sorted(
            f for f in clips_dir.glob("*.mp4")
            if f.stat().st_size > 1024  # skip tiny stub files
        )
        if not clip_files:
            logger.warning("No real clip files found — cannot render final video")
            return ""

        concat_list = final_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{f.resolve()}'" for f in clip_files),
            encoding="utf-8",
        )

        cmd = [
            self.ffmpeg_path,
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            "-y", str(output_path),
        ]
        logger.info(f"Running FFmpeg assembly...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr[-500:]}")
            return ""
        logger.info(f"Final video rendered: {output_path}")
        return str(output_path)
