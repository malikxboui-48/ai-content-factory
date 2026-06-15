"""Creates and manages per-project output folders."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .utils.slugify import slugify


class ProjectStore:
    def __init__(self, outputs_dir: Path = Path("outputs")):
        self.outputs_dir = Path(outputs_dir)

    def create(self, theme: str) -> Path:
        date_str = datetime.utcnow().strftime("%Y-%m-%d")
        slug = slugify(theme)
        project_id = f"{date_str}_{slug}"
        project_path = self.outputs_dir / project_id
        for subdir in ("images", "clips", "audio", "captions", "final"):
            (project_path / subdir).mkdir(parents=True, exist_ok=True)
        return project_path

    def get(self, project_path: Path) -> Path:
        project_path = Path(project_path)
        if not project_path.exists():
            raise FileNotFoundError(f"Project not found: {project_path}")
        return project_path
