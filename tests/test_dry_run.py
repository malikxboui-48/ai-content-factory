"""Test the full dry-run pipeline end to end."""

import pytest
from pathlib import Path
from content_factory.pipeline import run_pipeline
from content_factory.utils.json_io import read_json


EXPECTED_FILES = [
    "idea.json",
    "script.json",
    "shots.json",
    "image_prompts.json",
    "video_prompts.json",
    "voice_lines.json",
    "metadata.json",
    "qa_report.json",
    "manifest.json",
]


def test_dry_run_creates_project_folder(tmp_path):
    config_dir = Path(__file__).parent.parent / "config"
    project_path = run_pipeline(
        theme="green screen superhero argument",
        style_pack_name="meme_green_screen",
        dry_run=True,
        generate_assets=False,
        outputs_dir=tmp_path,
        config_dir=config_dir,
    )
    assert project_path.exists()


def test_dry_run_creates_all_artifacts(tmp_path):
    config_dir = Path(__file__).parent.parent / "config"
    project_path = run_pipeline(
        theme="green screen superhero argument",
        style_pack_name="meme_green_screen",
        dry_run=True,
        generate_assets=False,
        outputs_dir=tmp_path,
        config_dir=config_dir,
    )
    for filename in EXPECTED_FILES:
        artifact = project_path / filename
        assert artifact.exists(), f"Missing artifact: {filename}"
        content = artifact.read_text()
        assert len(content) > 0, f"Empty artifact: {filename}"


def test_dry_run_json_valid(tmp_path):
    config_dir = Path(__file__).parent.parent / "config"
    project_path = run_pipeline(
        theme="green screen superhero argument",
        style_pack_name="meme_green_screen",
        dry_run=True,
        generate_assets=False,
        outputs_dir=tmp_path,
        config_dir=config_dir,
    )
    for filename in EXPECTED_FILES:
        artifact = project_path / filename
        data = read_json(artifact)
        assert data is not None, f"Invalid JSON in: {filename}"


def test_dry_run_manifest_has_project_id(tmp_path):
    config_dir = Path(__file__).parent.parent / "config"
    project_path = run_pipeline(
        theme="green screen test",
        style_pack_name="meme_green_screen",
        dry_run=True,
        generate_assets=False,
        outputs_dir=tmp_path,
        config_dir=config_dir,
    )
    manifest = read_json(project_path / "manifest.json")
    assert "project_id" in manifest
    assert manifest["dry_run"] is True


def test_dry_run_no_stub_files_in_images(tmp_path):
    """In dry-run without generate_assets, images/ folder should be empty."""
    config_dir = Path(__file__).parent.parent / "config"
    project_path = run_pipeline(
        theme="test theme no assets",
        style_pack_name="meme_green_screen",
        dry_run=True,
        generate_assets=False,
        outputs_dir=tmp_path,
        config_dir=config_dir,
    )
    images = list((project_path / "images").iterdir())
    assert len(images) == 0, "Should not generate image stubs without generate_assets flag"
