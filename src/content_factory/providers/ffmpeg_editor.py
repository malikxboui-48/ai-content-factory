"""FFmpeg editor provider for final video assembly with voice muxing."""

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
            result = subprocess.run([self.ffmpeg_path, "-version"], capture_output=True, timeout=10)
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def assemble(self, project_path: Path, manifest) -> str:
        if not self._is_available():
            logger.warning("FFmpeg not available - skipping render")
            return ""

        clips_dir = project_path / "clips"
        audio_dir = project_path / "audio"
        final_dir = project_path / "final"
        final_dir.mkdir(parents=True, exist_ok=True)
        output_path = final_dir / "final.mp4"

        clip_files = sorted(f for f in clips_dir.glob("*.mp4") if f.stat().st_size > 1024)
        if not clip_files:
            logger.warning("No real clip files found - cannot render final video")
            return ""

        video_list = final_dir / "video_list.txt"
        video_list.write_text(
            "\n".join(f"file '{f.resolve().as_posix()}'" for f in clip_files),
            encoding="utf-8",
        )

        audio_files = sorted(
            f for f in audio_dir.glob("*.mp3") if f.stat().st_size > 1024
        ) if audio_dir.exists() else []

        cmd = [self.ffmpeg_path, "-y"]
        cmd += ["-f", "concat", "-safe", "0", "-i", str(video_list)]

        if audio_files:
            audio_list = final_dir / "audio_list.txt"
            audio_list.write_text(
                "\n".join(f"file '{f.resolve().as_posix()}'" for f in audio_files),
                encoding="utf-8",
            )
            cmd += ["-f", "concat", "-safe", "0", "-i", str(audio_list)]
            cmd += ["-map", "0:v:0", "-map", "1:a:0", "-shortest"]

        cmd += [
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(output_path),
        ]
        logger.info(f"Running FFmpeg assembly ({len(clip_files)} clips, {len(audio_files)} audio tracks)...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr[-500:]}")
            return ""
        logger.info(f"Final video rendered: {output_path}")
        return str(output_path)
