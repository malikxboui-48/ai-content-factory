"""QA Agent — reviews all artifacts and returns pass/fail report."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..providers.base import LLMProvider
from ..schemas import QAReport
from ..utils.json_io import write_json
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _load_prompt(project_root: Path) -> str:
    path = project_root / "prompts" / "qa_agent.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "You are the QA Agent. Review artifacts. Return valid JSON with pass/fail."


def run(llm: LLMProvider, project_path: Path, artifacts: dict, project_root: Path) -> QAReport:
    logger.info("Running QA Agent...")
    system_prompt = _load_prompt(project_root)
    user_message = f"qa_report\n\nArtifacts:\n{json.dumps(artifacts, indent=2, default=str)}"
    raw = llm.complete(system_prompt, user_message)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            raise ValueError(f"Could not parse JSON: {raw[:200]}")

    output = QAReport.model_validate(data)
    write_json(project_path / "qa_report.json", output)
    logger.info(f"QA: {output.status} (score {output.score}/100)")
    return output
