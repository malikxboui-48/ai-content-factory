"""FFmpeg editor: trim clips per scripted shot duration, concat, mux voice with apad."""

from __future__ import annotations

import json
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

    def _read_shot_durations(self, project_path: Path) -> dict:
        shots_path = project_path / "shots.json"
        if not shots_path.exists():
            return {}
        try:
            data = json.loads(shots_path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Could not read shots.json: {e}")
            return {}
        return {s.get("shot_id"): float(s.get("duration_seconds", 5.0)) for s in data.get("shots", [])}

    def _trim_clip(self, src: Path, dst: Path, duration: float) -> bool:
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", str(src),
            "-t", f"{duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "128k",
            str(dst),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.warning(f"Trim failed for {src.name}: {result.stderr[-200:]}")
            return False
        return dst.exists() and dst.stat().st_size > 1024

    def assemble(self, project_path: Path, manifest) -> str:
        if not self._is_available():
            logger.warning("FFmpeg not available - skipping render")
            return ""

        clips_dir = project_path / "clips"
        audio_dir = project_path / "audio"
        final_dir = project_path / "final"
        trimmed_dir = final_dir / "trimmed"
        final_dir.mkdir(parents=True, exist_ok=True)
        trimmed_dir.mkdir(parents=True, exist_ok=True)
        output_path = final_dir / "final.mp4"

        all_clips = sorted(f for f in clips_dir.glob("*.mp4") if f.stat().st_size > 1024)
        if not all_clips:
            logger.warning("No real clip files found - cannot render final video")
            return ""

        shot_durations = self._read_shot_durations(project_path)
        clip_files = []
        for clip in all_clips:
            shot_id = clip.stem
            target_dur = shot_durations.get(shot_id)
            if target_dur is not None and target_dur < 4.9:
                trimmed = trimmed_dir / f"{shot_id}_trim.mp4"
                if self._trim_clip(clip, trimmed, target_dur):
                    clip_files.append(trimmed)
                    logger.info(f"Trimmed {shot_id} to {target_dur:.2f}s")
                    continue
            clip_files.append(clip)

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
            cmd += [
                "-filter_complex",
                "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2[v];[1:a]apad[a]",
                "-map", "[v]", "-map", "[a]", "-shortest",
            ]
        else:
            cmd += [
                "-vf",
                "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            ]

        cmd += [
            "-c:v", "libx264", "-crf", "21", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(output_path),
        ]

        logger.info(f"Running FFmpeg assembly ({len(clip_files)} clips, {len(audio_files)} audio tracks)")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr[-500:]}")
            return ""
        logger.info(f"Final video rendered: {output_path}")
        return str(output_path)
