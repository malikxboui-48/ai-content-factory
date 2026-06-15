"""Test project folder creation and management."""

import pytest
from pathlib import Path
from content_factory.project_store import ProjectStore


def test_create_project(tmp_path):
    store = ProjectStore(tmp_path)
    project_path = store.create("green screen superhero argument")
    assert project_path.exists()
    for subdir in ("images", "clips", "audio", "captions", "final"):
        assert (project_path / subdir).exists()


def test_project_id_slugified(tmp_path):
    store = ProjectStore(tmp_path)
    project_path = store.create("Green Screen Superhero ARGUMENT!!!")
    assert " " not in project_path.name
    assert "!!!" not in project_path.name


def test_get_existing_project(tmp_path):
    store = ProjectStore(tmp_path)
    project_path = store.create("test theme")
    retrieved = store.get(project_path)
    assert retrieved == project_path


def test_get_missing_project(tmp_path):
    store = ProjectStore(tmp_path)
    with pytest.raises(FileNotFoundError):
        store.get(tmp_path / "nonexistent_project")


def test_slugify_long_theme(tmp_path):
    store = ProjectStore(tmp_path)
    long_theme = "a very long theme that goes on and on and on and should be truncated at sixty characters max"
    project_path = store.create(long_theme)
    assert project_path.exists()
