"""Test all Pydantic schemas with valid data."""

import pytest
from content_factory.schemas import (
    IdeaOutput, ScriptOutput, ShotsOutput,
    ImagePromptsOutput, VideoPromptsOutput,
    VoiceLinesOutput, MetadataOutput, QAReport, Manifest,
    ManifestProviders, ManifestFiles,
)


def test_idea_schema():
    data = {
        "ideas": [{
            "title": "Test Idea",
            "hook": "Monster enters furiously",
            "characters": ["Angry Monster", "Hero"],
            "conflict": "Broken wall argument",
            "visual_gimmick": "Wall reveals office",
            "punchline": "Worker asks for quiet",
            "estimated_duration": 25,
            "retention_reason": "Funny reveal",
        }],
        "selected_idea_index": 0,
    }
    out = IdeaOutput.model_validate(data)
    assert out.selected.title == "Test Idea"


def test_script_schema():
    data = {
        "title": "Test Script",
        "total_duration_seconds": 25,
        "beats": [{
            "timestamp_seconds": 0,
            "duration_seconds": 3,
            "action": "Monster enters",
            "dialogue": None,
            "sound_cues": ["crash"],
            "visual_notes": "Low angle shot",
        }],
        "hook_summary": "Monster crashes in",
        "payoff_summary": "Office reveal",
    }
    out = ScriptOutput.model_validate(data)
    assert out.total_duration_seconds == 25
    assert len(out.beats) == 1


def test_shots_schema():
    data = {
        "shots": [{
            "shot_id": "shot_01",
            "duration_seconds": 3,
            "location": "Studio",
            "characters": [{"name": "Monster", "action": "Enters", "expression": "Angry", "position": "Center"}],
            "camera": "Low angle",
            "action_description": "Monster bursts in",
            "dialogue": None,
            "required_image_prompt_summary": "Monster entering",
            "required_video_prompt_summary": "Monster motion",
            "audio_notes": "Crash SFX",
            "caption_text": "",
        }]
    }
    out = ShotsOutput.model_validate(data)
    assert out.shots[0].shot_id == "shot_01"


def test_qa_report_schema():
    data = {
        "status": "pass",
        "score": 90,
        "checks": [{"check_name": "RETENTION", "result": "pass", "notes": "Good hook", "fix": None}],
        "critical_issues": [],
        "warnings": [],
        "recommendations": [],
    }
    out = QAReport.model_validate(data)
    assert out.status == "pass"
    assert out.score == 90


def test_manifest_schema():
    data = {
        "project_id": "2026-06-15_test",
        "theme": "test theme",
        "duration_seconds": 25,
        "providers": {"llm": "stub", "image": "flux_stub", "video": "video_stub", "voice": "voice_stub", "editor": "ffmpeg"},
    }
    m = Manifest.model_validate(data)
    assert m.status == "draft"
    assert m.dry_run is True


def test_metadata_schema():
    data = {
        "title": "Test Title",
        "caption": "Test caption",
        "hashtags": ["#test"],
        "posting_notes": {"best_time": "evening", "platform_order": ["TikTok"], "content_warnings": []},
        "alt_titles": [],
    }
    out = MetadataOutput.model_validate(data)
    assert out.title == "Test Title"
