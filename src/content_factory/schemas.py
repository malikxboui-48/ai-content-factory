"""Pydantic schemas for all pipeline artifacts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ── Idea ──────────────────────────────────────────────────────────────────────

class Idea(BaseModel):
    title: str
    hook: str
    characters: list[str]
    conflict: str
    visual_gimmick: str
    punchline: str
    estimated_duration: int = Field(ge=10, le=60)
    retention_reason: str


class IdeaOutput(BaseModel):
    ideas: list[Idea]
    selected_idea_index: int = 0

    @property
    def selected(self) -> Idea:
        return self.ideas[self.selected_idea_index]


# ── Script ────────────────────────────────────────────────────────────────────

class ScriptBeat(BaseModel):
    timestamp_seconds: float
    duration_seconds: float
    action: str
    dialogue: str | None = None
    sound_cues: list[str] = Field(default_factory=list)
    visual_notes: str


class ScriptOutput(BaseModel):
    title: str
    total_duration_seconds: float
    beats: list[ScriptBeat]
    hook_summary: str
    payoff_summary: str


# ── Shots ─────────────────────────────────────────────────────────────────────

class ShotCharacter(BaseModel):
    name: str
    action: str
    expression: str
    position: str


class Shot(BaseModel):
    shot_id: str
    duration_seconds: float
    location: str
    characters: list[ShotCharacter]
    camera: str
    action_description: str
    dialogue: str | None = None
    required_image_prompt_summary: str
    required_video_prompt_summary: str
    audio_notes: str
    caption_text: str | None = None


class ShotsOutput(BaseModel):
    shots: list[Shot]


# ── Image Prompts ─────────────────────────────────────────────────────────────

class ImagePrompt(BaseModel):
    shot_id: str
    positive_prompt: str
    negative_prompt: str
    aspect_ratio: str = "9:16"
    style_tags: list[str] = Field(default_factory=list)
    character_reference_notes: str


class ImagePromptsOutput(BaseModel):
    image_prompts: list[ImagePrompt]


# ── Video Prompts ─────────────────────────────────────────────────────────────

class VideoPrompt(BaseModel):
    shot_id: str
    duration_seconds: float
    subject_action: str
    camera_motion: str
    emotion_arc: str
    physics_notes: str
    background_behavior: str
    consistency_notes: str
    full_prompt: str


class VideoPromptsOutput(BaseModel):
    video_prompts: list[VideoPrompt]


# ── Voice Lines ───────────────────────────────────────────────────────────────

class VoiceLine(BaseModel):
    line_id: str
    shot_id: str
    character: str
    text: str
    tone_notes: str
    estimated_duration_seconds: float
    voice_assignment: str


class SoundCue(BaseModel):
    cue_id: str
    shot_id: str
    description: str
    timing_seconds: float


class VoiceLinesOutput(BaseModel):
    voice_lines: list[VoiceLine]
    sound_cues: list[SoundCue]


# ── Metadata ──────────────────────────────────────────────────────────────────

class PostingNotes(BaseModel):
    best_time: str
    platform_order: list[str]
    content_warnings: list[str] = Field(default_factory=list)


class MetadataOutput(BaseModel):
    title: str
    caption: str
    hashtags: list[str]
    posting_notes: PostingNotes
    alt_titles: list[str] = Field(default_factory=list)


# ── QA ────────────────────────────────────────────────────────────────────────

class QACheck(BaseModel):
    check_name: str
    result: Literal["pass", "fail", "warning"]
    notes: str
    fix: str | None = None


class QAReport(BaseModel):
    status: Literal["pass", "fail"]
    score: int = Field(ge=0, le=100)
    checks: list[QACheck]
    critical_issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


# ── Manifest ──────────────────────────────────────────────────────────────────

class ManifestProviders(BaseModel):
    llm: str
    image: str
    video: str
    voice: str
    editor: str


class ManifestFiles(BaseModel):
    script: str = "script.json"
    shots: str = "shots.json"
    final_video: str = "final/final.mp4"


class Manifest(BaseModel):
    project_id: str
    status: Literal["draft", "assets_ready", "rendered", "qa_pass", "qa_fail"] = "draft"
    theme: str
    duration_seconds: float
    aspect_ratio: str = "9:16"
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    providers: ManifestProviders
    files: ManifestFiles = Field(default_factory=ManifestFiles)
    dry_run: bool = True
