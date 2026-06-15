"""Script Agent — writes timed scripts from selected ideas."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import IdeaOutput, ScriptOutput
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path) -> str:
    path = project_root / "prompts" / "script_agent.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are the Script Agent. Write a 15-45 second script. Return valid JSON only."


def run(llm: LLMProvider, idea_output: IdeaOutput, project_path: Path, project_root: Path) -> ScriptOutput:
    logger.info("Running Script Agent...")
    system_prompt = _load_prompt(project_root)
    user_message = f"script\n\nIdea:\n{idea_output.selected.model_dump_json(indent=2)}"
    raw = llm.complete(system_prompt, user_message)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            raise ValueError(f"Could not parse JSON: {raw[:200]}")

    output = ScriptOutput.model_validate(data)
    write_json(project_path / "script.json", output)
    logger.info(f"Script: {output.total_duration_seconds}s, {len(output.beats)} beats")
    return output
