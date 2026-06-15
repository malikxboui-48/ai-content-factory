"""Idea Agent — generates and selects viral video concepts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import IdeaOutput
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path) -> str:
    path = project_root / "prompts" / "idea_agent.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are the Idea Agent. Generate video concepts. Return valid JSON only."


def run(llm: LLMProvider, theme: str, style_pack: dict, project_path: Path, project_root: Path) -> IdeaOutput:
    logger.info("Running Idea Agent...")
    system_prompt = _load_prompt(project_root)
    user_message = f"idea\n\nTheme: {theme}\n\nStyle pack:\n{json.dumps(style_pack, indent=2)}"
    raw = llm.complete(system_prompt, user_message)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            raise ValueError(f"Could not parse JSON from LLM: {raw[:200]}")

    output = IdeaOutput.model_validate(data)
    write_json(project_path / "idea.json", output)
    logger.info(f"Idea selected: {output.selected.title}")
    return output
