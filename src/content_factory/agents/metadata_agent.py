"""Metadata Agent — generates platform-ready titles, captions, and hashtags."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import MetadataOutput
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path) -> str:
    path = project_root / "prompts" / "metadata_agent.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are the Metadata Agent. Return platform-ready metadata as valid JSON."


def run(llm: LLMProvider, idea_data: dict, script_data: dict, style_pack: dict, project_path: Path, project_root: Path) -> MetadataOutput:
    logger.info("Running Metadata Agent...")
    system_prompt = _load_prompt(project_root)
    user_message = (
        f"metadata\n\nIdea:\n{json.dumps(idea_data, indent=2)}\n\n"
        f"Script:\n{json.dumps(script_data, indent=2)}\n\n"
        f"Style pack:\n{json.dumps(style_pack, indent=2)}"
    )
    raw = llm.complete(system_prompt, user_message)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            raise ValueError(f"Could not parse JSON: {raw[:200]}")

    output = MetadataOutput.model_validate(data)
    write_json(project_path / "metadata.json", output)
    logger.info(f"Metadata: {output.title}")
    return output
