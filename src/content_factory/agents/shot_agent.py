"""Shot Agent - generates shot list from script.

Defensively sanitizes the LLM output so a misbehaving model can't break the
schema: forces every shot to have empty characters (POV throwback rule),
fills sensible defaults for required fields the LLM omitted, drops shots
that are too broken to recover.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import ScriptOutput, ShotsOutput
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


def _sanitize_shots(data: dict) -> dict:
    """Force POV-throwback rules on every shot regardless of LLM behavior."""
    if not isinstance(data, dict):
        return {"shots": []}

    shots = data.get("shots") or []
    sanitized: list = []
    dropped = 0

    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            dropped += 1
            continue

        # Hard rule: POV means no characters. Override whatever LLM did.
        s["characters"] = []

        # Defaults for required fields. If the LLM omitted them, fill in.
        defaults = {
            "shot_id": f"shot_{len(sanitized) + 1:02d}",
            "duration_seconds": 2.0,
            "location": "empty store interior",
            "camera": "first-person POV, handheld with slight head bob",
            "action_description": "POV walk forward through the space",
            "required_image_prompt_summary": "first-person POV, completely empty store, no people",
            "required_video_prompt_summary": "slow handheld walk forward, slight head bob",
            "audio_notes": "ambient store sounds",
        }
        for key, default_val in defaults.items():
            if s.get(key) in (None, ""):
                s[key] = default_val

        # Optional fields - normalize to None if absent
        if "dialogue" not in s:
            s["dialogue"] = None
        if "caption_text" not in s:
            s["caption_text"] = None

        # Coerce duration to float (LLM sometimes returns string)
        try:
            s["duration_seconds"] = float(s["duration_seconds"])
        except (TypeError, ValueError):
            s["duration_seconds"] = 2.0

        sanitized.append(s)

    if dropped > 0:
        logger.warning(f"Dropped {dropped} malformed shot(s) from LLM output")
    logger.info(f"Sanitized {len(sanitized)} shots (forced characters=[] on each)")

    data["shots"] = sanitized
    return data


def run(llm: LLMProvider, script: ScriptOutput, project_path: Path, project_root: Path) -> ShotsOutput:
    logger.info("Running Shot Agent...")
    system_prompt = _load_prompt(project_root, "shot_agent.md", "You are the Shot Agent. Return valid JSON only.")
    user_message = f"shots\n\nScript:\n{script.model_dump_json(indent=2)}"
    raw_data = _parse(llm.complete(system_prompt, user_message))
    sanitized = _sanitize_shots(raw_data)
    output = ShotsOutput.model_validate(sanitized)
    write_json(project_path / "shots.json", output)
    logger.info(f"Shot list: {len(output.shots)} shots")
    return output
