"""Shot Agent — breaks scripts into numbered shots."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import ScriptOutput, ShotsOutput
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path) -> str:
    path = project_root / "prompts" / "shot_agent.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are the Shot Agent. Break the script into shots. Return valid JSON only."


def run(llm: LLMProvider, script_output: ScriptOutput, project_path: Path, project_root: Path) -> ShotsOutput:
    logger.info("Running Shot Agent...")
    system_prompt = _load_prompt(project_root)
    user_message = f"shots\n\nScript:\n{script_output.model_dump_json(indent=2)}"
    raw = llm.complete(system_prompt, user_message)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            raise ValueError(f"Could not parse JSON: {raw[:200]}")

    output = ShotsOutput.model_validate(data)
    write_json(project_path / "shots.json", output)
    logger.info(f"Shot list: {len(output.shots)} shots")
    return output
