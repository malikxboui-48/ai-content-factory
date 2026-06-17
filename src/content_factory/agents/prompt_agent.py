"""Prompt Agent — generates image and video prompts from shot list."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import ShotsOutput, ImagePromptsOutput, VideoPromptsOutput
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path, filename: str, fallback: str) -> str:
    path = project_root / "prompts" / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return fallback


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```\s*$", "", raw)
    return raw


def _parse(raw: str) -> dict:
    raw = _strip_fences(raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    candidate = m.group() if m else raw
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    try:
        from json_repair import repair_json
        return json.loads(repair_json(candidate))
    except Exception as e:
        raise ValueError(f"Could not parse JSON after repair: {candidate[:300]}") from e


def run_image_prompts(llm: LLMProvider, shots: ShotsOutput, project_path: Path, project_root: Path) -> ImagePromptsOutput:
    logger.info("Running Image Prompt Agent...")
    system_prompt = _load_prompt(project_root, "image_prompt_agent.md", "You are the Image Prompt Agent. Return valid JSON only.")
    user_message = f"image_prompts\n\nShots:\n{shots.model_dump_json(indent=2)}"
    output = ImagePromptsOutput.model_validate(_parse(llm.complete(system_prompt, user_message)))
    write_json(project_path / "image_prompts.json", output)
    logger.info(f"Image prompts: {len(output.image_prompts)}")
    return output


def run_video_prompts(llm: LLMProvider, shots: ShotsOutput, image_prompts: ImagePromptsOutput, project_path: Path, project_root: Path) -> VideoPromptsOutput:
    logger.info("Running Video Prompt Agent...")
    system_prompt = _load_prompt(project_root, "video_prompt_agent.md", "You are the Video Prompt Agent. Return valid JSON only.")
    user_message = (
        f"video_prompts\n\nShots:\n{shots.model_dump_json(indent=2)}\n\n"
        f"Image Prompts:\n{image_prompts.model_dump_json(indent=2)}"
    )
    output = VideoPromptsOutput.model_validate(_parse(llm.complete(system_prompt, user_message)))
    write_json(project_path / "video_prompts.json", output)
    logger.info(f"Video prompts: {len(output.video_prompts)}")
    return output
