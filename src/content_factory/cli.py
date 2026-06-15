"""CLI entry point for AI Content Factory."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

console = Console()

# Resolve directories relative to the installed package location
_HERE = Path(__file__).resolve().parent  # content_factory/
_SRC = _HERE.parent                      # src/
PROJECT_ROOT = _SRC.parent               # ai-content-factory/

OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CONFIG_DIR = PROJECT_ROOT / "config"


def _dry_run_default() -> bool:
    return os.environ.get("DRY_RUN", "true").lower() not in ("false", "0", "no")


@click.group()
def main():
    """AI Content Factory — local pipeline for short-form AI video production."""
    pass


@main.command()
def init():
    """Create project directories and verify configuration."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUTS_DIR / ".gitkeep").touch(exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    console.print("[green]✓[/green] Project directories ready.")
    console.print(f"  outputs/ → {OUTPUTS_DIR}")
    console.print(f"  config/  → {CONFIG_DIR}")
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        example = PROJECT_ROOT / ".env.example"
        if example.exists():
            env_file.write_text(example.read_text())
            console.print("[yellow]Created .env from .env.example — add your API keys.[/yellow]")
    else:
        console.print("[green]✓[/green] .env exists.")


@main.command()
@click.option("--count", default=1, show_default=True, help="Number of projects to generate")
@click.option("--theme", default="green screen superhero argument", show_default=True, help="Video theme")
@click.option("--style-pack", default="meme_green_screen", show_default=True, help="Style pack name")
@click.option("--dry-run/--no-dry-run", default=None, help="Override DRY_RUN env var")
@click.option("--generate-assets", is_flag=True, default=False, help="Generate image/video/audio assets via stubs")
def run(count, theme, style_pack, dry_run, generate_assets):
    """Generate one or more complete video project folders."""
    from .pipeline import run_pipeline

    if dry_run is None:
        dry_run = _dry_run_default()

    if not dry_run and not os.environ.get("OPENROUTER_API_KEY"):
        console.print("[yellow]Warning: OPENROUTER_API_KEY not set — using stub LLM.[/yellow]")

    console.print(f"[bold]AI Content Factory[/bold] | theme={theme!r} | dry_run={dry_run} | count={count}")

    for i in range(count):
        console.print(f"\n[cyan]Project {i+1}/{count}[/cyan]")
        try:
            project_path = run_pipeline(
                theme=theme,
                style_pack_name=style_pack,
                dry_run=dry_run,
                generate_assets=generate_assets,
                outputs_dir=OUTPUTS_DIR,
                config_dir=CONFIG_DIR,
            )
            console.print(f"[green]✓[/green] {project_path}")
            _list_artifacts(project_path)
        except Exception as e:
            console.print(f"[red]✗ Error:[/red] {e}")
            raise

    _print_next_steps(dry_run)


@main.command()
@click.option("--project", required=True, help="Path to project folder")
def resume(project):
    """Resume a failed project."""
    from .utils.json_io import read_json

    project_path = Path(project)
    if not project_path.exists():
        console.print(f"[red]Project not found:[/red] {project_path}")
        sys.exit(1)
    manifest_path = project_path / "manifest.json"
    if manifest_path.exists():
        m = read_json(manifest_path)
        console.print(f"Project: {m.get('project_id')} | Status: {m.get('status')}")
    console.print("[yellow]Resume: re-run with original theme to regenerate missing artifacts.[/yellow]")


@main.command()
@click.option("--project", required=True, help="Path to project folder")
def qa(project):
    """Run QA agent on an existing project."""
    from .agents.qa_agent import run as run_qa
    from .utils.json_io import read_json
    from .providers.openrouter_llm import StubLLM, OpenRouterLLM
    from .pipeline import PROJECT_ROOT

    project_path = Path(project)
    if not project_path.exists():
        console.print(f"[red]Project not found:[/red] {project_path}")
        sys.exit(1)

    dry_run = _dry_run_default()
    llm = StubLLM() if (dry_run or not os.environ.get("OPENROUTER_API_KEY")) else OpenRouterLLM()

    artifacts = {}
    for name in ("idea", "script", "shots", "image_prompts", "video_prompts", "voice_lines", "metadata"):
        p = project_path / f"{name}.json"
        if p.exists():
            artifacts[name] = read_json(p)

    report = run_qa(llm, project_path, artifacts, PROJECT_ROOT)
    color = "green" if report.status == "pass" else "red"
    console.print(f"[{color}]QA {report.status.upper()}[/{color}] | Score: {report.score}/100")
    for w in report.warnings:
        console.print(f"  [yellow]⚠[/yellow] {w}")
    for issue in report.critical_issues:
        console.print(f"  [red]✗[/red] {issue}")


@main.command()
@click.option("--project", required=True, help="Path to project folder")
def render(project):
    """Assemble final video from existing assets using FFmpeg."""
    from .providers.ffmpeg_editor import FFmpegEditor
    from .utils.json_io import read_json
    from .schemas import Manifest

    project_path = Path(project)
    if not project_path.exists():
        console.print(f"[red]Project not found:[/red] {project_path}")
        sys.exit(1)

    manifest_path = project_path / "manifest.json"
    manifest = Manifest.model_validate(read_json(manifest_path)) if manifest_path.exists() else None

    result = FFmpegEditor().assemble(project_path, manifest)
    if result:
        console.print(f"[green]✓ Rendered:[/green] {result}")
    else:
        console.print("[yellow]Render skipped — no real clip files found or FFmpeg unavailable.[/yellow]")


@main.command()
@click.option("--count", default=10, show_default=True, help="Number of projects")
@click.option("--style-pack", default="meme_green_screen", show_default=True)
@click.option("--dry-run/--no-dry-run", default=None)
def batch(count, style_pack, dry_run):
    """Generate a batch of video projects."""
    from .pipeline import run_pipeline

    if dry_run is None:
        dry_run = _dry_run_default()

    themes = [
        "green screen superhero argument",
        "tiny villain tries to take over the office",
        "gym monster vs yoga instructor",
        "robot chef burns everything",
        "wizard misreads the spell",
        "time traveler stuck in the wrong era",
        "giant monster scared of tiny bug",
        "superhero fails basic tasks",
        "villain has a terrible day off",
        "hero and villain stuck in elevator",
    ]

    console.print(f"[bold]Batch[/bold] | count={count} | style_pack={style_pack} | dry_run={dry_run}")
    for i in range(min(count, len(themes))):
        theme = themes[i % len(themes)]
        console.print(f"\n[cyan][{i+1}/{count}][/cyan] {theme}")
        try:
            project_path = run_pipeline(
                theme=theme,
                style_pack_name=style_pack,
                dry_run=dry_run,
                generate_assets=False,
                outputs_dir=OUTPUTS_DIR,
                config_dir=CONFIG_DIR,
            )
            console.print(f"[green]✓[/green] {project_path.name}")
        except Exception as e:
            console.print(f"[red]✗[/red] {e}")


def _list_artifacts(project_path: Path):
    names = ["idea.json", "script.json", "shots.json", "image_prompts.json",
             "video_prompts.json", "voice_lines.json", "metadata.json",
             "qa_report.json", "manifest.json"]
    for name in names:
        p = project_path / name
        status = "[green]✓[/green]" if p.exists() else "[red]✗[/red]"
        console.print(f"  {status} {name}")


def _print_next_steps(dry_run: bool):
    console.print("\n[bold dim]Next:[/bold dim]")
    if dry_run:
        console.print("  Set OPENROUTER_API_KEY in .env for LLM-generated content:")
        console.print("  [dim]python -m content_factory run --count 1 --theme 'your theme' --no-dry-run[/dim]")
    else:
        console.print("  [dim]python -m content_factory qa --project outputs/<id>[/dim]")
        console.print("  [dim]python -m content_factory render --project outputs/<id>[/dim]")


if __name__ == "__main__":
    main()
